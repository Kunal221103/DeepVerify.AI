"""Lazy image detector used as a supporting video signal."""

import logging

import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForImageClassification

from ai.image_batch import predict_image_classification_batch


LOGGER = logging.getLogger(__name__)
MODEL_NAME = "delpot/steganograph-ia-detector"
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

_processor = None
_model = None
_load_attempted = False
_load_error = None


def _load_model():
    global _processor, _model, _load_attempted, _load_error
    if _load_attempted:
        return _processor, _model

    _load_attempted = True
    try:
        LOGGER.info("Loading second image detector (%s)", MODEL_NAME)
        _processor = AutoImageProcessor.from_pretrained(MODEL_NAME)
        _model = AutoModelForImageClassification.from_pretrained(MODEL_NAME)
        _model.to(DEVICE)
        _model.eval()
        LOGGER.info("Second image detector ready on %s", DEVICE)
    except Exception as exc:
        _load_error = str(exc)
        _processor = None
        _model = None
        LOGGER.exception("Second image detector unavailable")

    return _processor, _model


def get_second_model_status():
    if not _load_attempted:
        return {"state": "not_loaded", "model": MODEL_NAME}
    if _model is None:
        return {"state": "unavailable", "model": MODEL_NAME}
    return {"state": "ready", "model": MODEL_NAME}


def predict_second(image_path):
    processor, model = _load_model()
    if processor is None or model is None:
        return None

    with Image.open(image_path) as source:
        image = source.convert("RGB")
    inputs = processor(images=image, return_tensors="pt")
    inputs = {key: value.to(DEVICE) for key, value in inputs.items()}

    with torch.no_grad():
        probabilities = torch.softmax(model(**inputs).logits, dim=-1)[0]

    labels = model.config.id2label
    return [
        {
            "label": labels[index],
            "confidence": round(float(probability) * 100, 2),
        }
        for index, probability in enumerate(probabilities)
    ]


def predict_second_batch(image_paths, batch_size=4):
    processor, model = _load_model()
    if processor is None or model is None:
        return [None] * len(image_paths)

    return predict_image_classification_batch(
        image_paths,
        processor,
        model,
        DEVICE,
        batch_size=batch_size,
    )
