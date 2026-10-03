"""Batched orchestration for the frame-level video detector ensemble."""

import torch

from ai.fourth_detector import predict_fourth, predict_fourth_batch
from ai.second_detector import predict_second, predict_second_batch
from ai.sdxl_detector import predict_sdxl, predict_sdxl_batch
from ai.video_ensemble import combine_visual_scores


MODEL_BATCH_SIZE = 8 if torch.cuda.is_available() else 4


def _fake_probability(predictions):
    if predictions is None:
        return None

    if isinstance(predictions, dict):
        if "fake_probability" in predictions:
            try:
                score = float(predictions["fake_probability"])
                if 0.0 <= score <= 1.0:
                    score *= 100.0
                return max(0.0, min(100.0, score))
            except (TypeError, ValueError):
                return None
        predictions = predictions.get("raw_predictions", [])

    fake = 0.0
    real = 0.0
    found_fake = False
    found_real = False
    for item in predictions if isinstance(predictions, list) else []:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label", "")).lower().strip()
        try:
            confidence = float(item.get("confidence", item.get("score", 0)))
        except (TypeError, ValueError):
            continue
        if 0.0 <= confidence <= 1.0:
            confidence *= 100.0

        if any(term in label for term in (
            "ai-generated", "ai generated", "ai_generated", "artificial",
            "fake", "deepfake", "synthetic", "spoof",
        )):
            fake = max(fake, confidence)
            found_fake = True
        elif any(term in label for term in (
            "human", "real", "authentic", "natural", "bonafide",
        )):
            real = max(real, confidence)
            found_real = True

    if found_fake:
        return max(0.0, min(100.0, fake))
    if found_real:
        return max(0.0, min(100.0, 100.0 - real))
    return None


def _predict_in_chunks(paths, batch_predict, single_predict, model_name):
    predictions = []
    for start in range(0, len(paths), MODEL_BATCH_SIZE):
        chunk = paths[start:start + MODEL_BATCH_SIZE]
        try:
            chunk_predictions = batch_predict(chunk, batch_size=len(chunk))
            if len(chunk_predictions) != len(chunk):
                raise ValueError(
                    f"{model_name} returned {len(chunk_predictions)} outputs "
                    f"for {len(chunk)} frames"
                )
        except Exception as exc:
            print(f"{model_name} batch inference failed; retrying individually: {exc}")
            chunk_predictions = []
            for path in chunk:
                try:
                    chunk_predictions.append(single_predict(path))
                except Exception as single_exc:
                    print(f"{model_name} failed for {path}: {single_exc}")
                    chunk_predictions.append(None)
        predictions.extend(chunk_predictions)
    return predictions


def analyze_sampled_frames(frame_paths):
    """Run each visual model in small batches and combine its frame scores."""
    paths = list(frame_paths)
    if not paths:
        return []

    model2_results = _predict_in_chunks(
        paths, predict_second_batch, predict_second, "Model 2"
    )
    model3_results = _predict_in_chunks(
        paths, predict_sdxl_batch, predict_sdxl, "Model 3"
    )
    model4_results = _predict_in_chunks(
        paths, predict_fourth_batch, predict_fourth, "Model 4"
    )

    frame_results = []
    for model2, model3, model4 in zip(
        model2_results, model3_results, model4_results
    ):
        model2_fake = _fake_probability(model2)
        model3_fake = _fake_probability(model3)
        model4_fake = _fake_probability(model4)
        ensemble = combine_visual_scores(
            model2_fake,
            model3_fake,
            model4_fake,
        )
        frame_results.append({
            "model_2_fake": round(model2_fake, 2) if model2_fake is not None else None,
            "model_3_fake": round(model3_fake, 2) if model3_fake is not None else None,
            "model_4_fake": round(model4_fake, 2) if model4_fake is not None else None,
            "model_4_weight": round(ensemble["model4_weight"], 3),
            "model_4_consensus_gap": (
                round(ensemble["model4_consensus_gap"], 2)
                if ensemble["model4_consensus_gap"] is not None
                else None
            ),
            "model_4_status": ensemble["model4_status"],
            "frame_fake_probability": (
                round(ensemble["fake_probability"], 2)
                if ensemble["fake_probability"] is not None
                else None
            ),
        })
    return frame_results
