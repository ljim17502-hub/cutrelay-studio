import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "assets/demo.webm"
SRT = ROOT / "examples/demo.srt"


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg not installed")
class InstalledSkill(unittest.TestCase):
    def test_skill_folder_only_and_human_review(self):
        with TemporaryDirectory() as work:
            base = Path(work)
            skill = base / "installed"
            shutil.copytree(ROOT / "skills/cutrelay", skill)
            cli = skill / "scripts/cutrelay.py"
            source = base / "source.webm"
            subs = base / "input.srt"
            shutil.copyfile(MEDIA, source)
            shutil.copyfile(SRT, subs)
            original = hashlib.sha256(source.read_bytes()).hexdigest()

            def run(*args, ok=True):
                p = subprocess.run([sys.executable, str(cli), *args], cwd=base, capture_output=True, text=True)
                if ok:
                    self.assertEqual(p.returncode, 0, p.stderr)
                    return json.loads(p.stdout)
                self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
                return p.stderr

            def data(path):
                return json.loads((base / path).read_text())

            self.assertEqual(run("doctor")["status"], "ready")
            first = run("plan", "source.webm", "--srt", "input.srt", "-o", "draft.json")
            self.assertGreater(first["pending"], 1)
            draft = run("review", "draft.json")
            self.assertEqual(draft["source"]["sha256"], original)
            self.assertTrue(all(x["status"] == "pending" for x in draft["clips"]))
            self.assertEqual(run("preview", "draft.json", "source.webm", "clip-01", "-o", "sample.mp4")["status"],
                             "preview-only")
            self.assertGreater((base / "sample.mp4").stat().st_size, 1000)
            self.assertEqual(data("draft.json"), draft)
            self.assertIn("no approved", run("render", "draft.json", "source.webm", "-o", "delivery", ok=False))
            self.assertFalse((base / "delivery").exists())
            self.assertIn("explicit human confirmation",
                          run("decide", "draft.json", "source.webm", "clip-01", "--decision", "approve",
                              "-o", "approved.json", ok=False))
            self.assertFalse((base / "approved.json").exists())
            run("decide", "draft.json", "source.webm", "clip-01", "--decision", "approve",
                "--confirmed-by-user", "-o", "approved.json")
            self.assertEqual(run("render", "approved.json", "source.webm", "-o", "delivery")["clips"], 1)
            manifest = data("delivery/manifest.json")
            self.assertEqual([x["id"] for x in manifest["clips"]], ["clip-01"])
            self.assertTrue(manifest["source"]["planHashMatched"])
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), original)
            self.assertEqual(data("draft.json"), draft)
            self.assertIn("File exists", run("plan", "source.webm", "-o", "draft.json", ok=False))
            original_bytes = source.read_bytes()
            source.write_bytes(original_bytes[:-1] + bytes([original_bytes[-1] ^ 1]))
            self.assertIn("SHA-256",
                          run("decide", "draft.json", "source.webm", "clip-01", "--decision", "approve",
                              "--confirmed-by-user", "-o", "wrong.json", ok=False))
            self.assertFalse((base / "wrong.json").exists())

    def test_manual_add(self):
        with TemporaryDirectory() as work:
            cli = ROOT / "cutrelay.py"
            base = Path(work)
            def call(*args):
                p = subprocess.run([sys.executable, str(cli), *map(str,args)], cwd=base, capture_output=True, text=True)
                self.assertEqual(p.returncode,0,p.stderr)
                return json.loads(p.stdout)
            self.assertEqual(call("plan",MEDIA,"-o","empty.json")["pending"],0)
            call("add","empty.json","opening","--in-ms",500,"--out-ms",1500,"--title","Opening","-o","manual.json")
            self.assertEqual(call("review","manual.json")["clips"][0]["status"],"pending")

    def test_srt_encoding_error_is_actionable_and_does_not_write_a_plan(self):
        with TemporaryDirectory() as work:
            base = Path(work)
            shutil.copytree(ROOT / "skills/cutrelay", base / "installed")
            cli = base / "installed/scripts/cutrelay.py"
            source = base / "source.webm"
            shutil.copyfile(MEDIA, source)
            srt = base / "opening captions.srt"
            cue = "1\n00:00:01,000 --> 00:00:02,000\n开场\n"
            out = base / "plan.json"

            def plan():
                return subprocess.run(
                    [sys.executable, str(cli), "plan", str(source), "--srt", str(srt), "-o", str(out)],
                    cwd=base, capture_output=True, text=True,
                )

            for encoding in ("utf-16", "gbk", "utf-16-le"):
                with self.subTest(encoding=encoding):
                    srt.write_bytes(cue.encode(encoding))
                    result = plan()
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertIn("opening captions.srt", result.stderr)
                    self.assertIn("Save it as UTF-8 and retry", result.stderr)
                    self.assertFalse(out.exists())

            for encoding in ("utf-8", "utf-8-sig"):
                with self.subTest(encoding=encoding):
                    srt.write_bytes(cue.encode(encoding))
                    result = plan()
                    self.assertEqual(result.returncode, 0, result.stderr)
                    clip, = json.loads(out.read_text(encoding="utf-8"))["clips"]
                    self.assertEqual((clip["inMs"], clip["outMs"], clip["status"]), (1000, 2000, "pending"))
                    out.unlink()
