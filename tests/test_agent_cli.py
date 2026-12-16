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
            short = [(s, s + 200) for s in range(0, 38400, 3200)]
            cases = [
                ("exact", cues[:12], cues[:12], []),
                ("over", cues[:13], cues[:12], cues[12:13]),
                ("late", cues, cues[:12], cues[12:]),
                ("short-first", [(0, 100), *cues[1:]], cues[1:13], cues[13:]),
                ("short-tail", [*cues[:12], (120000, 120100)], cues[:12], []),
                ("late-only", [*short, (38400, 40900)], [(38400, 40900)], []),
                ("none-eligible", short, [], []),
                ("source-end", [(0, 1000), (241000, 243000), (242000, 243000),
                                (249000, 250000), (251000, 250000)],
                 [(0, 1000), (241000, 242000)], []),
                ("exact-source-end", [(241000, 242000)], [(241000, 242000)], []),
                ("minimum-and-merged", [(0, 249), (3200, 3450), (6400, 6600), (6700, 6900)],
                 [(3200, 3450), (6400, 6900)], []),
            ]

            def run(*args):
                return subprocess.run([sys.executable, str(cli), *args], cwd=base,
                                      capture_output=True, text=True)

            for name, spans, returned, omitted in cases:
                with self.subTest(name=name):
                    subs = base / f"{name}.srt"
                    subs.write_text("\n\n".join(
                        f"{i}\n{stamp(a)} --> {stamp(b)}\nMarker {a}"
                        for i, (a, b) in enumerate(spans, 1)
                    ) + "\n", encoding="utf-8")
                    dest = base / f"{name}.json"
                    p = run("plan", "source.mp4", "--srt", subs.name, "-o", dest.name)
                    if not returned:
                        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
                        self.assertIn("did not yield usable ranges", p.stderr)
                        self.assertFalse(dest.exists())
                        continue
                    self.assertEqual(p.returncode, 0, p.stderr)
                    result = json.loads(p.stdout)
                    self.assertEqual(result["pending"], len(returned))
                    self.assertEqual(result["srtCoverage"], {
                        "partial": bool(omitted),
                        "groupLimit": 12,
                        "sourceBounds": {
                            "clampedEndCues": 1 if name == "source-end" else 0,
                            "droppedPastEndCues": 2 if name == "source-end" else 0,
                        },
                        "omittedUsableGroups": len(omitted),
                        "firstOmittedRange": (
                            {"inMs": omitted[0][0], "outMs": omitted[0][1]} if omitted else None
                        ),
                        "returnedBounds": {"inMs": returned[0][0], "outMs": returned[-1][1]},
                    })
                    plan = json.loads(dest.read_text(encoding="utf-8"))
                    self.assertEqual(set(plan), {"source", "clips", "version"})
                    self.assertEqual(plan["version"], 1)
                    self.assertEqual([(c["inMs"], c["outMs"]) for c in plan["clips"]], returned)
                    self.assertTrue(all(c["status"] == "pending" for c in plan["clips"]))
                    if name == "late-only":
                        preview = run("preview", dest.name, "source.mp4", "clip-01", "-o", "late.mp4")
                        self.assertEqual(preview.returncode, 0, preview.stderr)
                        self.assertEqual(json.loads(preview.stdout)["status"], "preview-only")
                        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", "late.mp4",
                                        "-map", "0:v:0", "-f", "null", "-"], cwd=base, check=True)
                        self.assertEqual(json.loads(dest.read_text(encoding="utf-8")), plan)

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
