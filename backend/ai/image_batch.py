"""Small-batch helpers for image-classification inference."""

from contextlib import ExitStack

import torch
from PIL import Image


def _predict_image_chunk(image_paths, processor, model, device):
    with ExitStack() as stack:
        images = []
        for path in image_paths:
            source = stack.enter_context(Image.open(path))
            image = source.convert("RGB")
            stack.callback(image.close)
            images.append(image)
        inputs = processor(images=images, return_tensors="pt")
        inputs = {key: value.to(device) for key, value in inputs.items()}

        with torch.no_grad():
            probabilities = torch.softmax(
                model(**inputs).logits,
                dim=-1,
            ).detach().cpu().tolist()

    labels = model.config.id2label
    return [
        [
            {"label": labels[index], "confidence": round(score * 100.0, 2)}
            for index, score in enumerate(row)
        ]
        for row in probabilities
    ]


def predict_image_classification_batch(
    image_paths,
    processor,
    model,
    device,
    batch_size=4,
):
    """Classify image paths in batches, halving a chunk if CUDA runs out of memory."""
    paths = list(image_paths)
    if not paths:
        return []

    batch_size = max(1, int(batch_size))
    predictions = []

    def run_chunk(chunk):
        try:
            return _predict_image_chunk(chunk, processor, model, device)
        except torch.cuda.OutOfMemoryError:
            if len(chunk) <= 1:
                raise
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            midpoint = len(chunk) // 2
            return run_chunk(chunk[:midpoint]) + run_chunk(chunk[midpoint:])

    for start in range(0, len(paths), batch_size):
        predictions.extend(run_chunk(paths[start:start + batch_size]))

    return predictions
