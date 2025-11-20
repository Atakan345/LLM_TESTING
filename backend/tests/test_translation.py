from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

try:
    from bert_score import score as bert_score
except ImportError:
    bert_score = None

try:
    from comet import download_model, load_from_checkpoint
    HAS_COMET = True
except ImportError:
    HAS_COMET = False
    download_model = None
    load_from_checkpoint = None

try:
    from bleurt import score as bleurt_score
    bleurt_checkpoint = None
except ImportError:
    bleurt_score = None

from .common import wrap_result
from .openrouter import OpenRouterError, generate_with_openrouter

logger = logging.getLogger(__name__)

# Initialize models lazily
_COMET_MODEL = None
_BLEURT_SCORER = None

def _get_comet_model():
    global _COMET_MODEL
    if _COMET_MODEL is None and HAS_COMET:
        try:
            # Using a lightweight model for speed if available, or standard wmt20-comet-da
            model_path = download_model("Unbabel/wmt22-comet-da")
            _COMET_MODEL = load_from_checkpoint(model_path)
        except Exception as e:
            logger.error(f"Failed to load COMET model: {e}")
    return _COMET_MODEL

def _get_bleurt_scorer():
    global _BLEURT_SCORER
    if _BLEURT_SCORER is None and bleurt_score is not None:
        try:
            # This requires a downloaded checkpoint path. 
            # For now, we'll assume a default or skip if not configured.
            # In a real setup, we'd download BLEURT-20 or similar.
            # Since we can't easily download large files here, we might skip or mock.
            # _BLEURT_SCORER = bleurt_score.BleurtScorer() 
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
        
        try:
            response = generate_with_openrouter(
                model=model,
                prompt=full_prompt,
                api_key=api_key,
                url=url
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
    logger.info(f"BERTScore available: {bert_score is not None}")
    logger.info(f"COMET imported: {HAS_COMET}")

    # Initialize per-item scores in results
    for res in results:
        res["bert_score"] = None
        res["comet_score"] = None

    # BERTScore
    bert_score_avg = -1.0
    if bert_score and references:
        try:
            logger.info("Calculating BERTScore...")
            P, R, F1 = bert_score(candidates, references, lang="en", verbose=False)
            bert_score_avg = F1.mean().item()
            metrics["bert_score"] = bert_score_avg
            logger.info(f"BERTScore calculated. Avg: {bert_score_avg}")
            
            # Assign per-item scores
            for i, f1_val in enumerate(F1):
                if i < len(results):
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
            data = [{"src": s, "mt": c, "ref": r} for s, c, r in zip(sources, candidates, references)]
            model_output = model_comet.predict(data, batch_size=8, gpus=0, progress_bar=False)
            comet_val = model_output.system_score
            metrics["comet"] = comet_val
            logger.info(f"COMET calculated. System score: {comet_val}")
            
            # Assign per-item scores
            if hasattr(model_output, 'scores'):
                logger.info(f"Assigning COMET scores. Count: {len(model_output.scores)}")
                for i, score in enumerate(model_output.scores):
                    if i < len(results):
                        results[i]["comet_score"] = score
            else:
                logger.warning("COMET output object has no 'scores' attribute.")
        except Exception as e:
            logger.error(f"COMET calculation failed: {e}")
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
