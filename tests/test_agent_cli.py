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

    def test_srt_group_cap_reports_omitted_usable_intervals(self):
        with TemporaryDirectory() as work:
            base = Path(work)
            skill = base / "installed"
            shutil.copytree(ROOT / "skills/cutrelay", skill)
            cli = skill / "scripts/cutrelay.py"
            subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                 "color=s=64x64:r=1:d=242", "-c:v", "libx264", "-threads", "1", "source.mp4"],
                cwd=base, check=True,
            )

            def stamp(ms):
                return f"00:{ms//60000:02d}:{ms//1000%60:02d},{ms%1000:03d}"

            cues = [(s, s + 1000) for s in range(0, 240000, 10000)]
            cases = [
                ("exact", cues[:12], 12, 0, None, 0),
                ("over", cues[:13], 12, 1, 120000, 0),
                ("late", cues, 12, 12, 120000, 0),
                ("short-first", [(0, 100), *cues[1:]], 11, 12, 120000, 10000),
                ("short-tail", [*cues[:12], (120000, 120100)], 12, 0, None, 0),
            ]
            baseline = None
            for name, spans, pending, omitted, first_omitted, start in cases:
                with self.subTest(name=name):
                    subs = base / f"{name}.srt"
                    subs.write_text("\n\n".join(
                        f"{i}\n{stamp(a)} --> {stamp(b)}\nMarker {a}"
                        for i, (a, b) in enumerate(spans, 1)
                    ) + "\n", encoding="utf-8")
                    dest = base / f"{name}.json"
                    p = subprocess.run(
                        [sys.executable, str(cli), "plan", "source.mp4", "--srt", subs.name, "-o", dest.name],
                        cwd=base, capture_output=True, text=True,
                    )
                    self.assertEqual(p.returncode, 0, p.stderr)
                    result = json.loads(p.stdout)
                    self.assertEqual(result["pending"], pending)
                    self.assertEqual(result["srtCoverage"], {
                        "partial": omitted != 0,
                        "groupLimit": 12,
                        "omittedUsableGroups": omitted,
                        "firstOmittedRange": (
                            {"inMs": first_omitted, "outMs": first_omitted + 1000}
                            if first_omitted is not None else None
                        ),
                        "returnedBounds": {"inMs": start, "outMs": 111000},
                    })
                    plan = json.loads(dest.read_text(encoding="utf-8"))
                    self.assertEqual(set(plan), {"source", "clips", "version"})
                    self.assertEqual(plan["version"], 1)
                    self.assertTrue(all(c["status"] == "pending" for c in plan["clips"]))
                    if name == "exact":
                        baseline = plan
                    elif pending == 12:
                        self.assertEqual(plan, baseline)

    def test_manual_add(self):
        with TemporaryDirectory() as work:
            cli = ROOT / "cutrelay.py"
            base = Path(work)
            def call(*args):
                p = subprocess.run([sys.executable, str(cli), *map(str,args)], cwd=base, capture_output=True, text=True)
                self.assertEqual(p.returncode,0,p.stderr)
                return json.loads(p.stdout)
            result = call("plan", MEDIA, "-o", "empty.json")
            self.assertEqual(result["pending"], 0)
            self.assertNotIn("srtCoverage", result)
            call("add","empty.json","opening","--in-ms",500,"--out-ms",1500,"--title","Opening","-o","manual.json")
            self.assertEqual(call("review","manual.json")["clips"][0]["status"],"pending")
