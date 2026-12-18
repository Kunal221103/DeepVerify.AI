"""Lazy temporal VideoMAE detector used as a supporting video signal."""

import logging
from contextlib import ExitStack
from threading import Event, Lock

import torch
from PIL import Image
from transformers import VideoMAEForVideoClassification, VideoMAEImageProcessor


LOGGER = logging.getLogger(__name__)
MODEL_NAME = "eftt/VideoMae-ffc23-deepfake-detector"
MODEL_REVISION = "b18f2a0efed416f4a3f432a0a1a08ca8839fd2b7"
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
NUM_FRAMES = 16
MIN_UNIQUE_FRAMES = 8

_processor = None
_model = None
_load_attempted = False
_load_error = None
_fake_index = None
_load_lock = Lock()
_load_complete = Event()


def _resolve_fake_index(model):
    """Require an explicit real/fake class mapping from the pinned checkpoint."""
    id2label = {
        int(index): str(label).lower().strip()
        for index, label in model.config.id2label.items()
    }
    fake_indices = [
        index for index, label in id2label.items()
        if any(term in label for term in ("fake", "deepfake", "synthetic"))
    ]
    real_indices = [
        index for index, label in id2label.items()
        if any(term in label for term in ("real", "authentic", "genuine"))
    ]
    if len(fake_indices) != 1 or len(real_indices) != 1:
        raise ValueError("VideoMAE checkpoint has no unambiguous real/fake labels")
    if fake_indices[0] == real_indices[0]:
        raise ValueError("VideoMAE real and fake labels map to the same class")
    return fake_indices[0]


def _load_model():
    """Load the optional video model once, without blocking baseline scans."""
    global _processor, _model, _load_attempted, _load_error, _fake_index
    if _load_attempted:
        _load_complete.wait()
        return _processor, _model

    with _load_lock:
        if _load_attempted:
            _load_complete.wait()
            return _processor, _model

        _load_attempted = True
        try:
            LOGGER.info("Loading temporal video detector (%s)", MODEL_NAME)
            _processor = VideoMAEImageProcessor.from_pretrained(
                MODEL_NAME,
                revision=MODEL_REVISION,
            )
            _model = VideoMAEForVideoClassification.from_pretrained(
                MODEL_NAME,
                revision=MODEL_REVISION,
            )
            _fake_index = _resolve_fake_index(_model)
            configured_frames = int(
                getattr(_model.config, "num_frames", NUM_FRAMES)
            )
            if configured_frames != NUM_FRAMES:
                raise ValueError(
                    f"Expected {NUM_FRAMES} frames, checkpoint expects "
                    f"{configured_frames}"
                )
            _model.to(DEVICE)
            _model.eval()
            _load_error = None
            LOGGER.info("Temporal video detector ready on %s", DEVICE)
        except Exception as exc:
            _load_error = str(exc)
            LOGGER.exception("Temporal video detector unavailable")
            _processor = None
            _model = None
            _fake_index = None
        finally:
            _load_complete.set()
    return _processor, _model


def get_fourth_model_status():
    status = {
        "model": MODEL_NAME,
        "revision": MODEL_REVISION,
        "architecture": "VideoMAE",
        "task": "temporal_video_classification",
        "frames_per_clip": NUM_FRAMES,
    }
    if not _load_attempted:
        status["state"] = "not_loaded"
    elif not _load_complete.is_set():
        status["state"] = "loading"
    elif _model is None:
        status["state"] = "unavailable"
    else:
        status["state"] = "ready"
    return status


def _sample_indices(frame_count):
    if frame_count <= 1:
        return [0] * NUM_FRAMES
    return [
        round(index * (frame_count - 1) / (NUM_FRAMES - 1))
        for index in range(NUM_FRAMES)
    ]


def predict_fourth_video(frame_paths):
    """Return one temporal fake probability for a sampled video clip.

    Clips with fewer than eight distinct frames are skipped because repeating
    a handful of stills would not provide a meaningful temporal signal.
    """
    paths = list(frame_paths)
    if len(paths) < MIN_UNIQUE_FRAMES:
        return {
            "fake_probability": None,
            "status": "insufficient_frames",
            "frames_analyzed": 0,
            "unique_frames": len(paths),
        }

    processor, model = _load_model()
    if processor is None or model is None:
        return {
            "fake_probability": None,
            "status": "unavailable",
            "frames_analyzed": 0,
            "unique_frames": 0,
        }

    indices = _sample_indices(len(paths))
    unique_indices = sorted(set(indices))
    try:
        with ExitStack() as stack:
            images_by_index = {}
            for index in unique_indices:
                source = stack.enter_context(Image.open(paths[index]))
                image = source.convert("RGB")
                stack.callback(image.close)
                images_by_index[index] = image

            clip = [images_by_index[index] for index in indices]
            inputs = processor(clip, return_tensors="pt")
            inputs = {
                key: value.to(DEVICE)
                for key, value in inputs.items()
            }
            with torch.inference_mode():
                if DEVICE.type == "cuda":
                    with torch.autocast("cuda", dtype=torch.float16):
                        logits = model(**inputs).logits[0].float()
                else:
                    logits = model(**inputs).logits[0]
                probability = torch.softmax(logits, dim=-1)[_fake_index].item()

        return {
            "fake_probability": max(0.0, min(1.0, float(probability))),
            "status": "ready",
            "frames_analyzed": NUM_FRAMES,
            "unique_frames": len(unique_indices),
        }
    except Exception as exc:
        LOGGER.exception("Temporal video inference failed")
        return {
            "fake_probability": None,
            "status": "inference_error",
            "frames_analyzed": 0,
            "unique_frames": len(unique_indices),
            "error": str(exc),
        }
