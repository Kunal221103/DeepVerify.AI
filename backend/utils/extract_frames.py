import os
import cv2


def extract_frames(
    video_path,
    output_folder,
    max_frames=30,
    jpeg_quality=95
):
    """
    Extract representative frames from a video.

    Parameters
    ----------
    video_path : str
    output_folder : str
    max_frames : int
        Maximum frames to save.
    jpeg_quality : int
        JPEG quality (0-100)

    Returns
    -------
    dict
    """

    os.makedirs(output_folder, exist_ok=True)

    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():
        raise ValueError(f"Cannot open video: {video_path}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)

    if fps <= 0:
        fps = 30

    duration = total_frames / fps

    saved = 0
    if total_frames > 0:
        sample_count = min(total_frames, max_frames)
        denominator = max(sample_count - 1, 1)
        target_indices = [
            round(index * (total_frames - 1) / denominator)
            for index in range(sample_count)
        ]

        # Seeking lets long videos avoid decoding every intervening frame.
        seek_supported = True
        for frame_index in target_indices:
            if not cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index):
                seek_supported = False
                break
            success, frame = cap.read()
            if not success:
                seek_supported = False
                break
            filename = os.path.join(
                output_folder,
                f"frame_{saved:03d}.jpg"
            )

            cv2.imwrite(
                filename,
                frame,
                [
                    cv2.IMWRITE_JPEG_QUALITY,
                    jpeg_quality
                ]
            )

            saved += 1

        if not seek_supported:
            # Some codecs report a frame count but do not support accurate
            # seeking. Reopen and use the sequential fallback for compatibility.
            cap.release()
            cap = cv2.VideoCapture(video_path)
            saved = 0
            step = max(1, total_frames // max_frames)
            frame_index = 0
            while saved < max_frames:
                success, frame = cap.read()
                if not success:
                    break
                if frame_index % step == 0:
                    filename = os.path.join(
                        output_folder,
                        f"frame_{saved:03d}.jpg"
                    )
                    cv2.imwrite(
                        filename,
                        frame,
                        [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality]
                    )
                    saved += 1
                frame_index += 1
    else:
        # Some containers do not report a frame count. Fall back to sequential
        # decoding, retaining the existing bounded-frame behavior.
        while saved < max_frames:
            success, frame = cap.read()
            if not success:
                break

            filename = os.path.join(
                output_folder,
                f"frame_{saved:03d}.jpg"
            )
            cv2.imwrite(
                filename,
                frame,
                [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality]
            )
            saved += 1

    cap.release()

    return {

        "frames_saved": saved,

        "total_frames": total_frames,

        "fps": round(fps, 2),

        "duration": round(duration, 2)

    }
