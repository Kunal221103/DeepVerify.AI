"""Lazy DFDC-trained visual detector for frame-level video analysis.

This remains a supporting signal: the checkpoint is a frame classifier, not a
temporal video model, and its reported test metrics are not a substitute for a
benchmark on this application's own videos.
"""

import logging

import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForImageClassification
from ai.image_batch import predict_image_classification_batch


LOGGER = logging.getLogger(__name__)
MODEL_NAME = "Adieee5/deepfake-detection-ViT-CrossTraining"
MODEL_REVISION = "344e8ad0f7cd9830f6ef3de34a06c17f7be0261b"
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
# The pinned model card lists its classes in this order. Some exported
# checkpoints lose id2label metadata and fall back to LABEL_0 / LABEL_1.
FALLBACK_ID2LABEL = {0: "Deepfake", 1: "Real"}

_processor = None
_model = None
_load_attempted = False
_load_error = None


def _labels_are_usable(id2label, num_labels):
    labels = [str(label).lower() for label in id2label.values()]
    has_fake_label = any(
        term in label
        for label in labels
        for term in ("fake", "deepfake", "synthetic")
    )
    has_real_label = any(
        term in label
        for label in labels
        for term in ("real", "authentic", "genuine")
    )
    return len(id2label) == num_labels and has_fake_label and has_real_label


def _set_semantic_labels(model):
    config = model.config
    id2label = {
        int(index): str(label)
        for index, label in config.id2label.items()
    }
    if _labels_are_usable(id2label, config.num_labels):
        config.id2label = id2label
        return

    label2id = getattr(config, "label2id", {}) or {}
    reversed_labels = {}
    for label, index in label2id.items():
        try:
            reversed_labels[int(index)] = str(label)
        except (TypeError, ValueError):
            continue

    if _labels_are_usable(reversed_labels, config.num_labels):
        config.id2label = reversed_labels
        config.label2id = {
            label: index for index, label in reversed_labels.items()
        }
        return

    if config.num_labels == len(FALLBACK_ID2LABEL):
        config.id2label = FALLBACK_ID2LABEL.copy()
        config.label2id = {
            label: index
            for index, label in config.id2label.items()
        }
        LOGGER.warning(
            "Model 4 checkpoint has generic class labels; applying the "
            "documented Deepfake/Real order for the pinned revision"
        )
        return

    raise ValueError(
        "Model 4 checkpoint does not provide a usable binary class mapping"
    )


def _load_model():
    """Load once, without preventing video scans when the optional model fails."""
    global _processor, _model, _load_attempted, _load_error
    if _load_attempted:
        return _processor, _model

    _load_attempted = True
    try:
        LOGGER.info("Loading fourth video detector (%s)", MODEL_NAME)
        _processor = AutoImageProcessor.from_pretrained(
            MODEL_NAME,
            revision=MODEL_REVISION,
        )
        _model = AutoModelForImageClassification.from_pretrained(
            MODEL_NAME,
            revision=MODEL_REVISION,
        )

        _set_semantic_labels(_model)
        _model.to(DEVICE)
        _model.eval()
        _load_error = None
        LOGGER.info("Fourth video detector ready on %s", DEVICE)
    except Exception as exc:
        # This detector is an enhancement. Preserve existing scan capability if
        # its initial model download or initialization is unavailable.
        _load_error = str(exc)
        LOGGER.exception("Fourth video detector unavailable")
        _processor = None
        _model = None
    return _processor, _model


def get_fourth_model_status():
    if not _load_attempted:
        return {"state": "not_loaded", "model": MODEL_NAME}
    if _model is None:
        return {"state": "unavailable", "model": MODEL_NAME}
    return {"state": "ready", "model": MODEL_NAME}


def predict_fourth(image_path):
    """Return class predictions, or None when the optional model is unavailable."""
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
        {"label": labels[index], "confidence": round(float(probability) * 100, 2)}
        for index, probability in enumerate(probabilities)
    ]


def predict_fourth_batch(image_paths, batch_size=4):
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
