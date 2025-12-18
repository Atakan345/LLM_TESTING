from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

try:
    from .common import wrap_result
    from .openrouter import OpenRouterError, generate_with_openrouter
except ImportError:
    from backend.tests.common import wrap_result
    from backend.tests.openrouter import OpenRouterError, generate_with_openrouter

logger = logging.getLogger(__name__)

# Environment variables for local Ollama support
JUDGE_URL = os.getenv("JUDGE_URL")
JUDGE_API_KEY = os.getenv("JUDGE_API_KEY", "ollama")

# Initialize models lazily
_COMET_MODEL = None
_BLEURT_SCORER = None

def _get_bert_score():
    try:
        from bert_score import score as bert_score
        return bert_score
    except ImportError:
        return None

def _get_comet_model():
    global _COMET_MODEL
    if _COMET_MODEL is None:
        try:
            from comet import download_model, load_from_checkpoint
            # Using a lightweight model for speed if available, or standard wmt20-comet-da
            model_path = download_model("Unbabel/wmt22-comet-da")
            _COMET_MODEL = load_from_checkpoint(model_path)
        except ImportError:
            logger.warning("COMET library not found.")
        except Exception as e:
            logger.error(f"Failed to load COMET model: {e}")
    return _COMET_MODEL

def _get_bleurt_scorer():
    global _BLEURT_SCORER
    if _BLEURT_SCORER is None:
        try:
            from bleurt import score as bleurt_score
            # This requires a downloaded checkpoint path. 
            # For now, we'll assume a default or skip if not configured.
            # In a real setup, we'd download BLEURT-20 or similar.
            # Since we can't easily download large files here, we might skip or mock.
            # _BLEURT_SCORER = bleurt_score.BleurtScorer() 
            pass
        except ImportError:
            pass
        except Exception as e:
            logger.error(f"Failed to load BLEURT scorer: {e}")
    return _BLEURT_SCORER

def run_test(prompt: Any, api_key: str, model: str, url: str) -> Dict[str, Any]:
    """
    Runs the translation test.
    
    Args:
        prompt: Can be a list of dicts (structured) or a string (legacy/fallback).
                Expected structure: [{"instruction": "...", "text": "...", "reference": "..."}, ...]
    """
    
    # 1. Parse Input
    items = []
    if isinstance(prompt, list):
        items = prompt
    elif isinstance(prompt, dict):
        items = [prompt]
    else:
        # Fallback for string input (unlikely to work well for scoring, but handles legacy)
        return wrap_result(
            test_name="translation",
            score=0.0,
            process=False,
            message="Invalid input format. Expected a list of translation items with source and reference.",
            details={"error": "invalid_input"},
            model=model
        )

    if not items:
        return wrap_result(
            test_name="translation",
            score=0.0,
            process=False,
            message="No translation items provided.",
            details={"error": "empty_input"},
            model=model
        )

    # 2. Generate Translations
    results = []
    sources = []
    references = []
    candidates = []
    
    success_count = 0
    
    for item in items:
        instruction = item.get("instruction", "Translate:")
        source_text = item.get("text", "")
        reference_text = item.get("reference", "")
        
        if not source_text:
            continue
            
        full_prompt = f"You are an expert translator. Translate the following text to English. Do not add explanations or extra text.\n\n{source_text}"
        
        # Use JUDGE_URL from .env if available
        effective_url = JUDGE_URL or url
        effective_api_key = JUDGE_API_KEY or api_key
        
        try:
            response = generate_with_openrouter(
                model=model,
                prompt=full_prompt,
                api_key=effective_api_key,
                url=effective_url
            )
            candidate_text = response.strip()
            
            results.append({
                "source": source_text,
                "reference": reference_text,
                "candidate": candidate_text,
                "instruction": instruction
            })
            
            sources.append(source_text)
            references.append(reference_text)
            candidates.append(candidate_text)
            success_count += 1
            
        except Exception as e:
            logger.error(f"Translation generation failed: {e}")
            results.append({
                "source": source_text,
                "reference": reference_text,
                "candidate": "",
                "error": str(e)
            })
            sources.append(source_text)
            references.append(reference_text)
            candidates.append("")

    if success_count == 0:
        return wrap_result(
            test_name="translation",
            score=0.0,
            process=False,
            message="Failed to generate any translations.",
            details={"results": results},
            model=model
        )

    # 3. Calculate Metrics
    metrics = {}
    
    logger.info(f"Starting metric calculation. Candidates: {len(candidates)}, References: {len(references)}")
    
    bert_score_func = _get_bert_score()
    logger.info(f"BERTScore available: {bert_score_func is not None}")

    # Initialize per-item scores in results
    for res in results:
        res["bert_score"] = None
        res["comet_score"] = None

    # BERTScore
    bert_score_avg = -1.0
    if bert_score_func and references:
        try:
            logger.info("Calculating BERTScore...")
            P, R, F1 = bert_score_func(candidates, references, lang="en", verbose=False)
            bert_score_avg = F1.mean().item()
            metrics["bert_score"] = bert_score_avg
            logger.info(f"BERTScore calculated. Avg: {bert_score_avg}")
            
            # Assign per-item scores
            for i, f1_val in enumerate(F1):
                if i < len(results):
                    if results[i].get("error"):
                        results[i]["bert_score"] = 0.0
                    else:
                        results[i]["bert_score"] = f1_val.item()
        except Exception as e:
            logger.error(f"BERTScore calculation failed: {e}")
            metrics["bert_score"] = 0.0
    else:
        logger.warning("Skipping BERTScore: Library not loaded or no references.")
        metrics["bert_score"] = -1.0 # Not available

    # COMET
    # COMET requires (src, mt, ref)
    comet_val = -1.0
    model_comet = _get_comet_model()
    logger.info(f"COMET model loaded: {model_comet is not None}")
    
    if model_comet and sources and references:
        try:
            logger.info("Calculating COMET...")
            # Use a simpler approach without PyTorch Lightning Trainer
            # Prepare data for COMET
            data = [{"src": src, "mt": mt, "ref": ref} for src, mt, ref in zip(sources, candidates, references)]
            
            # Workaround for multiprocessing_context bug on macOS with Apple Silicon
            # The COMET library's predict() method checks torch.backends.mps.is_available()
            # and sets multiprocessing_context="fork" when it's True, but with num_workers=0,
            # which causes a ValueError. We'll temporarily monkey-patch this check.
            import torch
            
            # Save original function
            original_mps_is_available = None
            if hasattr(torch.backends, 'mps') and hasattr(torch.backends.mps, 'is_available'):
                original_mps_is_available = torch.backends.mps.is_available
                # Replace with a function that returns False
                torch.backends.mps.is_available = lambda: False
            
            try:
                # Now call predict() - it won't set multiprocessing_context
                model_output = model_comet.predict(data, batch_size=8, gpus=0)
                
                # Extract scores from output
                if hasattr(model_output, "system_score"):
                    comet_val = model_output.system_score
                    scores = model_output.scores
                elif isinstance(model_output, tuple):
                    comet_val = model_output[0]
                    scores = model_output[1]
                elif isinstance(model_output, dict):
                    comet_val = model_output.get("system_score", 0.0)
                    scores = model_output.get("scores", [])
                else:
                    logger.warning(f"Unexpected COMET output type: {type(model_output)}")
                    comet_val = 0.0
                    scores = [0.0] * len(data)
                
                # Ensure scores is a list of floats
                if hasattr(scores, "tolist"):
                    scores = scores.tolist()
                
            finally:
                # Restore original function
                if original_mps_is_available is not None:
                    torch.backends.mps.is_available = original_mps_is_available
            
            comet_val = sum(scores) / len(scores) if scores else -1.0
            metrics["comet"] = comet_val
            logger.info(f"COMET calculated. System score: {comet_val}")
            
            # Assign per-item scores
            for i, score in enumerate(scores):
                if i < len(results):
                    if results[i].get("error"):
                        results[i]["comet_score"] = 0.0
                    else:
                        results[i]["comet_score"] = score
                    
        except Exception as e:
            logger.error(f"COMET calculation failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
            metrics["comet"] = -1.0
    else:
        logger.warning("Skipping COMET: Model not loaded or missing data.")
        metrics["comet"] = -1.0

    # BLEURT
    metrics["bleurt"] = -1.0 
    
    # ESIM
    metrics["esim"] = -1.0

    # 4. Final Score
    # Use COMET as the main score if available, otherwise fallback to BERTScore
    final_score = 0.0
    
    if metrics["comet"] != -1.0:
        # COMET scores are typically raw, but for the UI "score" we might want a 0-100 representation if possible.
        # However, COMET is unbounded (though usually -1 to 1). 
        # Let's just use the raw value * 100 for visibility, or keep it raw if it's standard.
        # Standard COMET is often reported as is. But the UI expects 0-100 usually.
        # Let's map it: 0.8 -> 80, etc.
        final_score = metrics["comet"] * 100
    elif metrics["bert_score"] != -1.0:
        final_score = metrics["bert_score"] * 100
    
    display_score = final_score

    message = f"Translated {success_count} items. BERTScore: {metrics.get('bert_score', -1):.4f}, COMET: {metrics.get('comet', -1):.4f}"

    return wrap_result(
        test_name="translation",
        score=display_score,
        process=True,
        message=message,
        details={
            "metrics": metrics,
            "results": results
        },
        model=model
    )
