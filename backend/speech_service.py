import logging
import subprocess
import tempfile
from pathlib import Path


logger = logging.getLogger(__name__)

SCRIPT_PATH = Path(__file__).resolve().parent / "transcribe.ps1"
MAX_AUDIO_BYTES = 4 * 1024 * 1024


def transcribe_wav(wav_bytes: bytes) -> str:
    """
    Turn a 16-bit PCM WAV recording into text
    with the Windows dictation engine.
    """

    if not wav_bytes or len(wav_bytes) < 44:
        return ""

    if len(wav_bytes) > MAX_AUDIO_BYTES:
        raise ValueError("Recording is too long.")

    if not wav_bytes.startswith(b"RIFF"):
        raise ValueError("Recording must be a WAV file.")

    with tempfile.NamedTemporaryFile(
        suffix=".wav",
        delete=False
    ) as handle:

        handle.write(wav_bytes)
        wav_path = Path(handle.name)

    try:

        completed = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(SCRIPT_PATH),
                "-WavPath",
                str(wav_path)
            ],
            capture_output=True,
            text=True,
            timeout=25,
            check=False
        )

        if completed.returncode != 0:

            logger.error(
                "Windows transcription failed: %s",
                completed.stderr.strip()
            )

            raise RuntimeError(
                "Could not transcribe that recording."
            )

        return completed.stdout.strip()

    finally:

        wav_path.unlink(missing_ok=True)
