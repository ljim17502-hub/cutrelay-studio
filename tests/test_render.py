import json
from pathlib import Path
import shutil
import tempfile
import unittest

import cutrelay

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "examples" / "demo-plan.json"
MEDIA = ROOT / "assets" / "demo.webm"


class Checks(unittest.TestCase):
    def test_validation_and_cover(self):
        source, clips = cutrelay.load_plan(PLAN)
        self.assertEqual(source["sha256"], cutrelay.digest(MEDIA))
        self.assertEqual(len([c for c in clips if c["status"] == "approved"]), 1)
        self.assertIn("&lt;", cutrelay.cover({"title": "<script>"}))
        self.assertNotIn("<script>", cutrelay.cover({"title": "<script>"}))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg not installed")
    def test_render_and_identity(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            out = root / "delivery"
            source_hash = cutrelay.digest(MEDIA)
            records = cutrelay.render(PLAN, MEDIA, out)
            self.assertEqual([i["id"] for i in records], ["opening-hook"])
            self.assertEqual(sorted(i.name for i in out.iterdir()),
                             ["handoff.md", "manifest.json", "opening-hook.cover.svg", "opening-hook.mp4"])
            payload = json.loads((out / "manifest.json").read_text())
            item = payload["clips"][0]
            self.assertTrue(payload["source"]["planHashMatched"])
            self.assertEqual((item["output"]["width"], item["output"]["height"]), (1080, 1920))
            self.assertLess(abs(item["output"]["durationMs"] - 5400), 150)
            self.assertEqual(item["sha256"], cutrelay.digest(out / item["file"]))
            self.assertEqual(source_hash, cutrelay.digest(MEDIA))
            with self.assertRaisesRegex(ValueError, "already exists"):
                cutrelay.render(PLAN, MEDIA, out)
            wrong = root / "demo.webm"
            data = bytearray(MEDIA.read_bytes())
            data[-1] ^= 1
            wrong.write_bytes(data)
            missing = root / "rejected"
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                cutrelay.render(PLAN, wrong, missing, allow_unverified=True)
            self.assertFalse(missing.exists())
