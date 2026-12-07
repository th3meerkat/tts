"""Exceptions shared by the whole package."""

from typing import Any

ERROR_CODES = {
    "invalid_profile_name": "the profile name has characters that are not allowed",
    "profile_exists": "a profile with that name already exists",
    "profile_not_found": "the profile does not exist",
    "profile_incomplete": "the profile lacks ref.wav or a usable ref.txt",
    "audio_not_found": "the input audio file does not exist",
    "unsupported_audio": "the audio extension is not supported",
    "undecodable_audio": "the audio file could not be decoded",
    "invalid_timestamp": "a timestamp is not SS, MM:SS or HH:MM:SS",
    "segment_out_of_range": "start/end are negative, reversed or past the audio",
    "segment_too_short": "the selected segment is shorter than the minimum",
    "segment_silent": "the selected segment is silent",
    "no_speech": "Whisper transcribed no speech",
    "text_blank": "the text is empty or only whitespace",
    "text_too_long": "the text is longer than the per-call limit",
    "output_truncated": "the model hit its token budget before finishing",
    "synthesis_failed": "the model produced unusable audio",
    "unknown_speaker": "the speaker transformation does not exist",
    "no_voice": "no voiced speech was found to transform",
    "transform_failed": "the speaker transformation produced unusable audio",
    "invalid_output": "the output path is not a usable .wav file",
    "invalid_seed": "the seed is not an integer between 0 and 2**64 - 1",
    "busy": "another job is running or uses that resource",
    "invalid_path": "the audio path is not a .wav file inside out/",
    "audio_file_not_found": "no audio file exists at that path inside out/",
    "upload_too_large": "the uploaded file exceeds the size limit",
    "invalid_request": "the request body or parameters are malformed",
    "job_not_found": "no job with that id is known",
    "not_found": "the API route does not exist",
    "method_not_allowed": "the HTTP method is not allowed on that route",
    "ffmpeg_missing": "ffmpeg or ffprobe is not installed",
    "internal_error": "an unexpected server error; see the server log",
}


class TtsError(Exception):
    """An error whose message is meant to be shown to the user.

    `code` is a stable key from ERROR_CODES that clients can translate, and
    `params` holds the values needed to build a translated message.
    """

    def __init__(
        self,
        detail: str,
        code: str = "internal_error",
        params: dict[str, Any] | None = None,
    ) -> None:
        """Store the English detail, the error code and its parameters."""
        super().__init__(detail)
        self.code = code
        self.params = params or {}
