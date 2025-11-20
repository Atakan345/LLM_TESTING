from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

try:
    from bert_score import score as bert_score
except ImportError:
    bert_score = None

try:
    from comet import download_model, load_from_checkpoint
    comet_model = None
except ImportError:
    comet_model = None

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
    if _COMET_MODEL is None and comet_model is not None:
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
            
        full_prompt = f"{instruction}\n\n{source_text}"
        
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
    
    # BERTScore
    if bert_score and references:
        try:
            P, R, F1 = bert_score(candidates, references, lang="en", verbose=False)
            metrics["bert_score"] = F1.mean().item()
        except Exception as e:
            logger.error(f"BERTScore calculation failed: {e}")
            metrics["bert_score"] = 0.0
    else:
        metrics["bert_score"] = -1.0 # Not available

    # COMET
    # COMET requires (src, mt, ref)
    comet_val = -1.0
    model_comet = _get_comet_model()
    if model_comet and sources and references:
        try:
            data = [{"src": s, "mt": c, "ref": r} for s, c, r in zip(sources, candidates, references)]
            model_output = model_comet.predict(data, batch_size=8, gpus=0)
            comet_val = model_output.system_score
        except Exception as e:
            logger.error(f"COMET calculation failed: {e}")
    metrics["comet"] = comet_val

    # BLEURT
    # Skipping strict implementation for now as it requires a large checkpoint download.
    metrics["bleurt"] = -1.0 
    
    # ESIM
    # Not implemented (requires custom model)
    metrics["esim"] = -1.0

    # 4. Final Score (Average of available metrics or just BERTScore for now)
    # Normalizing scores to 0-100 range for display if possible, or keeping raw.
    # BERTScore F1 is 0-1. COMET is usually around 0-1 (can be unbounded but usually correlates).
    
    final_score = 0.0
    valid_metrics = 0
    
    if metrics["bert_score"] != -1.0:
        final_score += metrics["bert_score"]
        valid_metrics += 1
        
    # COMET is often raw, maybe we don't average it directly into a 0-100 percentage without normalization.
    # We'll just display it.
    
    display_score = (final_score / valid_metrics * 100) if valid_metrics > 0 else 0.0

    message = f"Translated {success_count} items. BERTScore: {metrics['bert_score']:.4f}, COMET: {metrics['comet']:.4f}"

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
