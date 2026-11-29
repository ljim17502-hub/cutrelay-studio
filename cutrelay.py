#!/usr/bin/env python3
"""Local renderer for CutRelay v1 plans. Python 3.9+, FFmpeg and FFprobe."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape

ID = re.compile(r"[a-z0-9-]{1,40}")
SHA = re.compile(r"[a-f0-9]{64}")
PROFILES = {"source", "vertical"}
STATES = {"pending", "approved", "held"}


def required(condition, message):
    if not condition:
        raise ValueError(message)


def text(value, length, label, nonempty=False):
    required(isinstance(value, str) and len(value.encode("utf-16-le")) // 2 <= length
             and (not nonempty or bool(value.strip())), f"Invalid {label}.")
    return value.strip()


def load_plan(path):
    required(path.stat().st_size <= 256 * 1024, "Plan exceeds 256 KB.")
    plan = json.loads(path.read_text(encoding="utf-8-sig"))
    required(isinstance(plan, dict) and type(plan.get("version")) is int and plan["version"] == 1,
             "Expected a CutRelay v1 plan.")
    source, clips = plan.get("source"), plan.get("clips")
    required(isinstance(source, dict) and isinstance(clips, list) and len(clips) <= 100,
             "Plan source or clip list is invalid.")
    source = dict(source)
    source["name"] = text(source.get("name"), 255, "source name", True)
    dur, size = source.get("durationMs"), source.get("bytes")
    required(type(dur) is int and 1 <= dur <= 86400000
             and type(size) is int and 0 <= size <= 2**53 - 1, "Invalid source duration or size.")
    if "sha256" in source:
        required(isinstance(source["sha256"], str) and SHA.fullmatch(source["sha256"]),
                 "Invalid SHA-256 checksum.")
    ids, clean = set(), []
    for c in clips:
        required(isinstance(c, dict), "Invalid clip.")
        key = c.get("id")
        required(isinstance(key, str) and ID.fullmatch(key) and key not in ids, "Invalid or duplicate clip ID.")
        ids.add(key)
        start, stop = c.get("inMs"), c.get("outMs")
        required(type(start) is int and type(stop) is int and 0 <= start < stop <= dur
                 and stop - start >= 250, f"{key}: range is invalid or shorter than 250 ms.")
        require_enum = lambda val, opts: isinstance(val, str) and val in opts
        required(require_enum(c.get("status"), STATES) and require_enum(c.get("profile"), PROFILES),
                 f"{key}: invalid status or profile.")
        clean.append({"id": key, "inMs": start, "outMs": stop,
                      "title": text(c.get("title"), 100, "title", True), "note": text(c.get("note"), 1000, "note"),
                      "status": c["status"], "profile": c["profile"]})
    return source, sorted(clean, key=lambda c: c["inMs"])


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run(args):
    proc = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    if proc.returncode:
        raise ValueError((proc.stderr.strip() or "Command failed.")[-1800:])
    return proc.stdout


def probe(path):
    raw = json.loads(run(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
                          "-show_entries", "format=duration:stream=codec_type,width,height",
                          "-of", "json", str(path.resolve())]))
    dur = float(raw.get("format", {}).get("duration", "nan"))
    video = next((s for s in raw.get("streams", []) if s.get("codec_type") == "video"), None)
    required(math.isfinite(dur) and dur > 0 and video and video.get("width", 0) > 0
             and video.get("height", 0) > 0, "Media has no readable video stream or duration.")
    return {"durationMs": round(dur*1000), "width": video["width"], "height": video["height"]}


def verify_source(source, media, allow_unverified=False):
    required(media.is_file() and media.suffix.lower() in {".mp4", ".mov", ".m4v", ".webm", ".mkv"},
             "Supply a local MP4, MOV, M4V, WebM or MKV.")
    required(media.stat().st_size == source["bytes"], "Media file size differs from plan.")
    actual_sha = digest(media)
    if source.get("sha256"):
        required(actual_sha == source["sha256"], "Media SHA-256 differs from plan.")
        verified = True
    else:
        required(allow_unverified and media.name == source["name"],
                 "Plan lacks a verified checksum. Recheck the media and explicitly pass --allow-unverified-source.")
        verified = False
    actual = probe(media)
    required(abs(actual["durationMs"] - source["durationMs"]) <= 120, "Media duration differs from plan.")
    return {"name": media.name, "bytes": media.stat().st_size, "sha256": actual_sha, "planHashMatched": verified, **actual}


def cover(clip):
    # Plain text between XML tags. No remote assets, injected markup or embedded code.
    content = "".join(c for c in " ".join(clip["title"].split()) if ord(c) >= 32 and c not in "\ufffe\uffff")
    lines = [escape(content[i:i+13]) for i in range(0, len(content), 13)]
    spans = "".join(f'<tspan x="96" dy="88">{line}</tspan>' for line in lines)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920" viewBox="0 0 1080 1920">'
            '<rect width="1080" height="1920" fill="#211a2b"/><rect x="64" y="78" width="952" height="1764" rx="39" fill="none" stroke="#60516e" stroke-width="3"/>'
            '<circle cx="858" cy="352" r="166" fill="#ff8768"/><path d="M96 584h888M96 1580h888" stroke="#8d789c" stroke-width="3"/>'
            '<text x="96" y="234" fill="#ffc7b9" font-family="sans-serif" font-size="30" letter-spacing="8">CUTRELAY / COVER DRAFT</text>'
            f'<text x="96" y="629" fill="#fff6fb" font-family="sans-serif" font-size="67" font-weight="700">{spans}</text>'
            '</svg>\n')


def handoff(source, clips):
    lines = ["# CutRelay 发布交接", "", "本地渲染包。未上传、未发布；请检查成片、字幕、封面和各平台要求。", "",
             "素材：" + " ".join(source["name"].split()), ""]
    for c in clips:
        lines += [f'## {c["id"]} · {" ".join(c["title"].split())}', "",
                  f'{c["inMs"]/1000:.3f}s → {c["outMs"]/1000:.3f}s · `{c["id"]}.mp4` / `{c["id"]}.cover.svg`',
                  "", c["note"] or "无备注。", ""]
    return "\n".join(lines)


def render(plan_path, media, out, allow_unverified=False):
    source, clips = load_plan(plan_path)
    approved = [c for c in clips if c["status"] == "approved"]
    required(approved, "There are no approved clips.")
    required(not out.exists() and not out.is_symlink(), "Output directory already exists; choose a new one.")
    required(out.parent.is_dir(), "Output parent must already exist.")
    verified = verify_source(source, media, allow_unverified)
    required(all(c["outMs"] <= verified["durationMs"] for c in approved),
             "An approved clip exceeds the probed media duration.")
    with tempfile.TemporaryDirectory(prefix=".cutrelay-", dir=out.parent) as name:
        stage = Path(name)
        artifacts = []
        for c in approved:
            item = stage / (c["id"] + ".mp4")
            vf = "pad=ceil(iw/2)*2:ceil(ih/2)*2"
            # Normalize display aspect ratio before fitting a vertical canvas.
            if c["profile"] == "vertical":
                vf = ("scale='max(2,trunc(iw*sar/2)*2)':ih,setsar=1,"
                      "scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                      "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1")
            run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-protocol_whitelist", "file,pipe",
                 "-ss", f'{c["inMs"]/1000:.3f}', "-i", str(media.resolve()),
                 "-t", f'{(c["outMs"]-c["inMs"])/1000:.3f}', "-map", "0:v:0", "-map", "0:a:0?",
                 "-map_metadata", "-1", "-map_chapters", "-1", "-vf", vf,
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-movflags", "+faststart", "-threads", "2", str(item.resolve())])
            output = probe(item)
            if c["profile"] == "vertical":
                required((output["width"], output["height"]) == (1080, 1920), "Unexpected vertical output size.")
            cover_file = stage / (c["id"] + ".cover.svg")
            cover_file.write_text(cover(c), encoding="utf-8")
            artifacts.append({**c, "file": item.name, "cover": cover_file.name, "sha256": digest(item), "output": output})
        required(digest(media) == verified["sha256"], "Source bytes changed during render; no outputs published.")
        (stage / "handoff.md").write_text(handoff(source, approved), encoding="utf-8")
        (stage / "manifest.json").write_text(json.dumps({"version": 1, "source": verified, "clips": artifacts},
                                                        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        out.mkdir()
        for file in stage.iterdir():
            shutil.move(str(file), out / file.name)
    return artifacts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    task = sub.add_parser("render", help="Render only approved clips into a new directory.")
    task.add_argument("plan", type=Path)
    task.add_argument("source", type=Path)
    task.add_argument("-o", "--output", required=True, type=Path)
    task.add_argument("--allow-unverified-source", action="store_true",
                      help="Allow plans without a checksum after a manual source check. Known mismatches are always rejected.")
    args = parser.parse_args(argv)
    try:
        records = render(args.plan, args.source, args.output, args.allow_unverified_source)
    except (ValueError, OSError, TypeError) as error:
        print(f"CutRelay: {error}", file=sys.stderr)
        return 2
    print(f"Rendered {len(records)} approved clip(s) with a local handoff manifest.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
