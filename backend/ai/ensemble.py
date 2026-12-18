"""Conservative image-model aggregation with explicit disagreement state."""

from typing import Any


IMAGE_MODEL_DISAGREEMENT_GAP = 35.0
FAKE_THRESHOLD = 65.0
REAL_THRESHOLD = 35.0


def _to_percent(value):
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    if 0.0 <= score <= 1.0:
        score *= 100.0
    return max(0.0, min(100.0, score))


def get_fake_probability(predictions: Any, positive_labels: list[str]):
    """Extract fake-side model evidence; unavailable outputs stay unavailable."""
    if predictions is None:
        return None

    if isinstance(predictions, dict):
        direct_fake = _to_percent(predictions.get("fake_probability"))
        if direct_fake is not None:
            return direct_fake
        direct_real = _to_percent(predictions.get("real_probability"))
        if direct_real is not None:
            return 100.0 - direct_real
        predictions = predictions.get("raw_predictions", [])

    if not isinstance(predictions, list):
        return None

    fake_terms = {
        str(label).lower().replace("_", "-").strip()
        for label in positive_labels
    }
    fake_terms.update(("fake", "deepfake", "synthetic", "artificial"))
    real_terms = ("real", "human", "authentic", "genuine", "natural", "bonafide")
    fake_scores = []
    real_scores = []

    for prediction in predictions:
        if not isinstance(prediction, dict):
            continue
        label = str(prediction.get("label", "")).lower().strip()
        confidence = _to_percent(
            prediction.get("confidence", prediction.get("score"))
        )
        if confidence is None:
            continue
        normalized = label.replace("_", "-").replace(" ", "-")
        if any(term in normalized for term in fake_terms):
            fake_scores.append(confidence)
        elif any(term in label for term in real_terms):
            real_scores.append(confidence)

    if fake_scores:
        return max(fake_scores)
    if real_scores:
        return 100.0 - max(real_scores)
    return None


def calculate_ensemble(
    model1_predictions,
    model2_predictions,
    model3_predictions,
):
    """Average available model evidence and mark large cross-model conflicts."""
    scores = {
        "model_1": get_fake_probability(
            model1_predictions,
            ["ai-generated", "aigenerated", "fake", "artificial", "synthetic"],
        ),
        "model_2": get_fake_probability(
            model2_predictions,
            ["ai-generated", "ai_generated", "fake", "artificial", "synthetic"],
        ),
        "model_3": get_fake_probability(
            model3_predictions,
            ["ai-generated", "ai_generated", "fake", "artificial", "synthetic"],
        ),
    }
    available = [score for score in scores.values() if score is not None]
    if not available:
        return {
            "verdict": "UNKNOWN",
            "score": 0.0,
            "fake_probability": 50.0,
            "real_probability": 50.0,
            "evidence_status": "unavailable",
            "model_agreement_gap": None,
            "model_count": 0,
            "model_evidence": {
                name: {
                    "fake_probability": None,
                    "real_probability": None,
                }
                for name in scores
            },
        }

    fake_score = sum(available) / len(available)
    real_score = 100.0 - fake_score
    gap = max(available) - min(available) if len(available) > 1 else None

    if len(available) == 1:
        evidence_status = "limited_single_model"
        verdict = "SUSPICIOUS"
    elif gap >= IMAGE_MODEL_DISAGREEMENT_GAP:
        evidence_status = "disagreement"
        verdict = "SUSPICIOUS"
    else:
        evidence_status = "agreement"
        if fake_score >= FAKE_THRESHOLD:
            verdict = "DEEPFAKE"
        elif fake_score <= REAL_THRESHOLD:
            verdict = "AUTHENTIC"
        else:
            verdict = "SUSPICIOUS"

    return {
        "verdict": verdict,
        "score": round(max(fake_score, real_score), 2),
        "fake_probability": round(fake_score, 2),
        "real_probability": round(real_score, 2),
        "evidence_status": evidence_status,
        "model_agreement_gap": round(gap, 2) if gap is not None else None,
        "model_count": len(available),
        "model_evidence": {
            name: {
                "fake_probability": round(score, 2) if score is not None else None,
                "real_probability": round(100.0 - score, 2)
                if score is not None
                else None,
            }
            for name, score in scores.items()
        },
    }
