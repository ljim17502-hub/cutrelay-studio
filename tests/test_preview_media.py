import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


CLI = Path(__file__).resolve().parents[1] / "skills/cutrelay/scripts/cutrelay.py"


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg not installed")
class PreviewMedia(unittest.TestCase):
    def test_preview_rejects_audio_only_tail_before_creating_destination(self):
        with TemporaryDirectory() as work:
            base = Path(work)
            source = base / "audio-longer-than-video.mp4"
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error",
                "-f", "lavfi", "-i", "color=c=blue:s=160x90:r=24:d=1",
                "-f", "lavfi", "-i", "sine=frequency=880:sample_rate=48000:duration=4",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(source),
            ], check=True, capture_output=True, text=True)

            def call(*args, expected=0):
                result = subprocess.run(
                    [sys.executable, str(CLI), *args], cwd=base, capture_output=True, text=True
                )
                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                return result

            call("plan", source.name, "-o", "source.json")
            call("add", "source.json", "tail", "--in-ms", "2000", "--out-ms", "3000",
                 "--title", "Audio-only tail", "-o", "tail.json")
            original = (base / "tail.json").read_bytes()
            bad = call("preview", "tail.json", source.name, "tail", "-o", "tail.mp4", expected=2)
            self.assertIn("Preview has no readable video output", bad.stderr)
            self.assertFalse((base / "tail.mp4").exists())
            self.assertEqual((base / "tail.json").read_bytes(), original)
            self.assertFalse(list(base.glob(".cutrelay-preview-*")))

            call("add", "source.json", "head", "--in-ms", "0", "--out-ms", "500",
                 "--title", "Picture and sound", "-o", "head.json")
            good = call("preview", "head.json", source.name, "head", "-o", "head.mp4")
            self.assertEqual(json.loads(good.stdout)["status"], "preview-only")
            subprocess.run(
                ["ffmpeg", "-v", "error", "-i", str(base / "head.mp4"),
                 "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"],
                check=True, capture_output=True, text=True,
            )
