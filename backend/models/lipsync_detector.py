"""Fast, bounded mouth-motion sampling for optional video diagnostics."""

import math

import cv2
import mediapipe as mp
import numpy as np


TARGET_SAMPLE_FPS = 4.0
MAX_SAMPLED_FRAMES = 240
MAX_PROCESSING_WIDTH = 640
mp_face_mesh = mp.solutions.face_mesh


def detect_lipsync(video_path):
    """Measure mouth-motion variation without claiming audio/video sync."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Cannot open video: {video_path}")

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    if not math.isfinite(fps) or fps <= 0:
        fps = 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = total_frames / fps if total_frames > 0 else 0.0
    target_samples = min(
        MAX_SAMPLED_FRAMES,
        max(1, math.ceil(duration * TARGET_SAMPLE_FPS))
        if duration > 0
        else MAX_SAMPLED_FRAMES,
    )

    if total_frames > 0:
        target_indices = (
            [0]
            if target_samples == 1
            else [
                round(index * (total_frames - 1) / (target_samples - 1))
                for index in range(target_samples)
            ]
        )
        sampled_fps = round(target_samples / duration, 2) if duration else 0.0
    else:
        target_indices = None
        sampled_fps = round(min(fps, TARGET_SAMPLE_FPS), 2)

    face_mesh = mp_face_mesh.FaceMesh(
        static_image_mode=False,
        max_num_faces=1,
        refine_landmarks=False,
    )
    mouth_movements = []
    sampled_frames = 0
    decoded_frames = 0

    def process_frame(frame):
        nonlocal sampled_frames
        height, width = frame.shape[:2]
        if width > MAX_PROCESSING_WIDTH:
            resized_height = max(
                1,
                round(height * MAX_PROCESSING_WIDTH / width),
            )
            frame = cv2.resize(
                frame,
                (MAX_PROCESSING_WIDTH, resized_height),
                interpolation=cv2.INTER_AREA,
            )

        result = face_mesh.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        sampled_frames += 1
        if result.multi_face_landmarks:
            landmarks = result.multi_face_landmarks[0].landmark
            upper = landmarks[13]
            lower = landmarks[14]
            mouth_movements.append(
                float(np.hypot(upper.x - lower.x, upper.y - lower.y))
            )

    try:
        seek_failed = False
        if target_indices is not None:
            for target_index in target_indices:
                if not cap.set(cv2.CAP_PROP_POS_FRAMES, target_index):
                    seek_failed = True
                    break
                success, frame = cap.read()
                if not success:
                    seek_failed = True
                    break
                decoded_frames += 1
                process_frame(frame)

        if target_indices is None or seek_failed:
            # A few codecs report frame counts but cannot seek reliably.
            # Reopen and sample at a bounded rate as a compatibility fallback.
            cap.release()
            cap = cv2.VideoCapture(video_path)
            face_mesh.close()
            face_mesh = mp_face_mesh.FaceMesh(
                static_image_mode=False,
                max_num_faces=1,
                refine_landmarks=False,
            )
            mouth_movements.clear()
            sampled_frames = 0
            decoded_frames = 0
            stride = (
                max(1, math.ceil(total_frames / target_samples))
                if total_frames > 0
                else max(1, round(fps / TARGET_SAMPLE_FPS))
            )
            frame_index = 0
            while sampled_frames < MAX_SAMPLED_FRAMES:
                success, frame = cap.read()
                if not success:
                    break
                decoded_frames += 1
                if frame_index % stride == 0:
                    process_frame(frame)
                frame_index += 1
    finally:
        cap.release()
        face_mesh.close()

    if not mouth_movements:
        return {
            "lipsync_score": None,
            "frames_analyzed": sampled_frames,
            "total_frames": total_frames or decoded_frames,
            "sampled_fps": sampled_fps,
            "mouth_motion": None,
            "details": (
                "No face was detected in the sampled frames. Mouth motion "
                "sampling does not verify audio-video synchronization."
            ),
        }

    return {
        "lipsync_score": None,
        "frames_analyzed": sampled_frames,
        "total_frames": total_frames or decoded_frames,
        "sampled_fps": sampled_fps,
        "mouth_motion": round(float(np.std(mouth_movements)), 5),
        "details": (
            "Mouth movement only; this signal does not compare speech with "
            "mouth motion and is not a lip-sync verdict."
        ),
    }
