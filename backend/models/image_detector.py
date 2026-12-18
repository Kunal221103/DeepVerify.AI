"""Image detector entry point sharing the conservative image ensemble."""

import logging

from ai.ensemble import calculate_ensemble
from ai.inference import predict
from ai.second_detector import predict_second
from ai.sdxl_detector import predict_sdxl


LOGGER = logging.getLogger(__name__)


def _safe_predict(name, detector, image_path):
    try:
        return detector(image_path)
    except Exception:
        LOGGER.exception("%s unavailable for %s", name, image_path)
        return None


def detect_image(image_path):
    """Return an image score with agreement state and individual evidence."""
    model1 = _safe_predict("Image model 1", predict, image_path)
    model2 = _safe_predict("Image model 2", predict_second, image_path)
    model3 = _safe_predict("Image model 3", predict_sdxl, image_path)
    ensemble = calculate_ensemble(model1, model2, model3)

    return {
        "image_score": ensemble["real_probability"],
        "real_probability": ensemble["real_probability"],
        "fake_probability": ensemble["fake_probability"],
        "prediction": ensemble["verdict"],
        "confidence": ensemble["score"],
        "evidence_status": ensemble["evidence_status"],
        "model_agreement_gap": ensemble["model_agreement_gap"],
        "model_count": ensemble["model_count"],
        "model_evidence": ensemble["model_evidence"],
        "primary_model": model1,
        "secondary_model": ensemble["model_evidence"]["model_2"],
        "sdxl_model": ensemble["model_evidence"]["model_3"],
    }
