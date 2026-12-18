"""Video authenticity analysis using the existing Model 2 and Model 3 detectors."""

import os
import statistics

from ai.video_inference import analyze_sampled_frames


IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
MAX_VIDEO_FRAMES = 20


def _sample_paths(paths, limit=MAX_VIDEO_FRAMES):
    if len(paths) <= limit:
        return paths
    return [
        paths[round(index * (len(paths) - 1) / (limit - 1))]
        for index in range(limit)
    ]


def _mean_score(frame_results, key):
    scores = [result[key] for result in frame_results if result[key] is not None]
    return round(statistics.mean(scores), 2) if scores else None


def detect_video(frame_folder):
    """Analyze sampled video frames with the existing Model 2/3 ensemble."""
    frames = sorted(
        os.path.join(frame_folder, filename)
        for filename in os.listdir(frame_folder)
        if filename.lower().endswith(IMAGE_EXTENSIONS)
    )
    if not frames:
        raise ValueError(f"No frames found in: {frame_folder}")

    frames = _sample_paths(frames)
    frame_results = analyze_sampled_frames(frames)
    if not frame_results:
        raise ValueError("No video frames could be analyzed.")

    fake_scores = [
        result["frame_fake_probability"]
        for result in frame_results
        if result["frame_fake_probability"] is not None
    ]
    model2_fake = _mean_score(frame_results, "model_2_fake")
    model3_fake = _mean_score(frame_results, "model_3_fake")
    available = bool(fake_scores)
    mean_fake = statistics.mean(fake_scores) if available else None
    median_fake = statistics.median(fake_scores) if available else None
    video_fake = (
        round(median_fake * 0.70 + mean_fake * 0.30, 2)
        if available
        else 50.0
    )
    video_real = round(100.0 - video_fake, 2)
    fake_frames = sum(score >= 50 for score in fake_scores)

    return {
        "face_score": video_real,
        "fake_probability": video_fake,
        "real_probability": video_real,
        "frames_analyzed": len(frame_results),
        "frames_sampled": len(frames),
        "fake_frames": fake_frames if available else None,
        "fake_frame_ratio": (
            round(fake_frames / len(fake_scores) * 100.0, 2)
            if available
            else None
        ),
        "assessment_status": "complete" if available else "inconclusive",
        "assessment_message": None if available else "video_detectors_unavailable",
        "model_scores": {
            "model_2_fake_probability": model2_fake,
            "model_3_fake_probability": model3_fake,
        },
        "aggregation": {
            "mean_fake_probability": (
                round(mean_fake, 2) if available else None
            ),
            "median_fake_probability": (
                round(median_fake, 2) if available else None
            ),
        },
        "model": "DeepVerify Video Ensemble",
    }
