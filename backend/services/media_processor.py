import logging
import os

from utils.extract_frames import extract_frames
from utils.extract_audio import extract_audio


LOGGER = logging.getLogger(__name__)


class MediaProcessor:

    def process(self, filepath, media_type):

        result = {
            "frames_folder": None,
            "audio_path": None,
            "image_path": None,
            "thumbnail": None,
            "duration": None
        }

        if media_type == "video":

            video_name = os.path.splitext(
                os.path.basename(filepath)
            )[0]

            frame_folder = os.path.join(
                "temp",
                video_name
            )

            os.makedirs(frame_folder, exist_ok=True)

            # Extract sampled frames
            frame_info = extract_frames(
                filepath,
                frame_folder,
                max_frames=20,
            )

            try:
                audio_path = extract_audio(filepath)
                audio_error = None
            except Exception as exc:
                LOGGER.warning("Video audio extraction unavailable: %s", exc)
                audio_path = None
                audio_error = "no_usable_audio_track"

            result["frames_folder"] = frame_folder
            result["audio_path"] = audio_path
            result["audio_error"] = audio_error
            result["frame_info"] = frame_info
 
        elif media_type == "audio":

            result["audio_path"] = filepath

        elif media_type == "image":

            result["image_path"] = filepath

        else:

            raise ValueError(f"Unsupported media type: {media_type}")

        return result
