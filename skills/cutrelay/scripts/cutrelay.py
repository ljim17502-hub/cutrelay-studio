#!/usr/bin/env python3
"""CutRelay: local clip selection, human decision recording, preview and render. Python 3.9+."""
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


def media_path(media):
    required(media.is_file() and media.suffix.lower() in {".mp4", ".mov", ".m4v", ".webm", ".mkv"},
             "Supply a local MP4, MOV, M4V, WebM or MKV.")
    return {"name": media.name, "bytes": media.stat().st_size}


def new_source(media):
    info = media_path(media)
    actual = probe(media)
    required(250 <= actual["durationMs"] <= 86400000, "Source duration must be 0.25 seconds to 24 hours.")
    return {**info, "durationMs": actual["durationMs"], "sha256": digest(media)}


def verify_source(source, media, allow_unverified=False):
    info = media_path(media)
    required(info["bytes"] == source["bytes"], "Media file size differs from plan.")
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


def encode(media, c, item):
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
            encode(media, c, item)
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


def plan_doc(source, clips):
    return {"version": 1, "source": source, "clips": clips}


def write_new_plan(path, plan):
    """Never overwrite a source, previous plan, or user file."""
    serialized = json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
    required(len(serialized.encode("utf-8")) <= 256 * 1024, "Plan exceeds 256 KB.")
    with path.open("x", encoding="utf-8") as dest:
        dest.write(serialized)


def from_srt(path, duration):
    required(path.stat().st_size <= 2 * 1024 * 1024, "SRT exceeds 2 MB.")
    blocks = re.split(r"\n[ \t]*\n", path.read_text(encoding="utf-8-sig").strip())
    stamp = r"(\d{2}):([0-5]\d):([0-5]\d)[,.](\d{3})"
    timing = re.compile(rf"^\s*{stamp}\s+-->\s+{stamp}(?:\s|$)")
    def millis(parts):
        h, m, sec, ms = map(int, parts)
        return ((h*60+m)*60+sec)*1000+ms
    cues = []
    clamped_end = dropped_past_end = 0
    for block in blocks:
        lines = block.splitlines()
        for idx, line in enumerate(lines[:2]):
            m = timing.match(line)
            if not m:
                continue
            a, b = millis(m.groups()[:4]), millis(m.groups()[4:])
            words = " ".join(" ".join(lines[idx+1:]).split())
            if a < b and words:
                if a >= duration:
                    dropped_past_end += 1
                else:
                    if b > duration:
                        clamped_end += 1
                    cues.append((a, min(b, duration), words))
            break
    group_limit = 12
    groups = []
    window = None
    for a, b, words in sorted(cues):
        if window and (a-window[1]>2500 or b-window[0]>24000):
            groups.append(window)
            window = None
        if window:
            window = (window[0], max(b,window[1]),window[2])
        else:
            window = (a,b,words)
        if window[1]-window[0]>=10000:
            groups.append(window)
            window = None
    if window:
        groups.append(window)
    items = []
    seen = set()
    omitted = 0
    first_omitted = None
    for a,b,words in groups:
        if b-a<250 or (a,b) in seen:
            continue
        seen.add((a,b))
        # Ineligible and duplicate groups do not spend a candidate slot.
        if len(items) >= group_limit:
            omitted += 1
            if first_omitted is None:
                first_omitted = {"inMs":a,"outMs":b}
            continue
        items.append({"id":f"clip-{len(items)+1:02d}","inMs":a,"outMs":b,"title":words[:45].strip(),
                      "note":"Seeded from SRT timing; listen and review context.","status":"pending","profile":"source"})
    required(items, "SRT did not yield usable ranges. Check its timing and text.")
    return items, {
        "partial":omitted > 0, "groupLimit":group_limit, "omittedUsableGroups":omitted,
        "firstOmittedRange":first_omitted,
        "sourceBounds":{"clampedEndCues":clamped_end, "droppedPastEndCues":dropped_past_end},
        "returnedBounds":{"inMs":min(c["inMs"] for c in items), "outMs":max(c["outMs"] for c in items)},
    }


def choose(clips, clip_id):
    matches = [c for c in clips if c["id"] == clip_id]
    required(matches, f"Clip not found: {clip_id}")
    return matches[0]


def preview(plan_path, media, clip_id, destination, max_seconds):
    source, clips = load_plan(plan_path)
    c = choose(clips, clip_id)
    verified = verify_source(source, media)
    required(not destination.exists() and not destination.is_symlink() and destination.parent.is_dir()
             and destination.suffix.lower()==".mp4", "Choose a new MP4 path in an existing directory.")
    required(c["outMs"] <= verified["durationMs"], "Clip exceeds the probed duration.")
    limit_ms = max_seconds*1000
    shortened = {**c,"outMs":min(c["outMs"],c["inMs"]+limit_ms)}
    with tempfile.TemporaryDirectory(prefix=".cutrelay-preview-",dir=destination.parent) as staging:
        item=Path(staging)/"preview.mp4"
        encode(media,shortened,item)
        with item.open("rb") as src, destination.open("xb") as dest:
            shutil.copyfileobj(src,dest)
    return {"clip":c["id"],"file":str(destination),"status":"preview-only","truncated":shortened["outMs"]!=c["outMs"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Check installed FFmpeg and FFprobe.")
    task = sub.add_parser("plan", help="Create an immutable-source plan, optionally with pending SRT suggestions.")
    task.add_argument("source",type=Path)
    task.add_argument("--srt",type=Path)
    task.add_argument("-o","--output",required=True,type=Path)
    task = sub.add_parser("add", help="Add one pending range to a new plan revision.")
    task.add_argument("plan",type=Path)
    task.add_argument("clip_id")
    task.add_argument("--in-ms",type=int,required=True)
    task.add_argument("--out-ms",type=int,required=True)
    task.add_argument("--title",required=True)
    task.add_argument("--note",default="")
    task.add_argument("--profile",choices=sorted(PROFILES),default="source")
    task.add_argument("-o","--output",required=True,type=Path)
    task = sub.add_parser("review", help="Return the plan ranges and decision states as JSON.")
    task.add_argument("plan",type=Path)
    task = sub.add_parser("preview",help="Render a bounded review-only MP4 without changing approval.")
    task.add_argument("plan",type=Path)
    task.add_argument("source",type=Path)
    task.add_argument("clip_id")
    task.add_argument("-o","--output",required=True,type=Path)
    task.add_argument("--max-seconds",type=int,choices=range(1,121),default=30,metavar="1..120")
    task = sub.add_parser("decide",help="Record a human decision in a new plan revision.")
    task.add_argument("plan",type=Path)
    task.add_argument("source",type=Path)
    task.add_argument("clip_id")
    task.add_argument("--decision",choices=["approve","hold","reset"],required=True)
    task.add_argument("--confirmed-by-user",action="store_true",help="Only after a human explicitly approved this exact source and cut.")
    task.add_argument("-o","--output",required=True,type=Path)
    task = sub.add_parser("render", help="Render only approved clips into a new directory.")
    task.add_argument("plan", type=Path)
    task.add_argument("source", type=Path)
    task.add_argument("-o", "--output", required=True, type=Path)
    task.add_argument("--allow-unverified-source", action="store_true",
                      help="Legacy plans without a checksum only, after authorized manual source check.")
    args = parser.parse_args(argv)
    try:
        if args.command=="doctor":
            encoders = run(["ffmpeg","-hide_banner","-encoders"])
            run(["ffprobe","-version"])
            required(re.search(r"\blibx264\b",encoders) and re.search(r"\baac\b",encoders),
                     "FFmpeg needs libx264 and AAC encoders.")
            result={"status":"ready","ffmpeg":True,"ffprobe":True,"libx264":True,"aac":True}
        elif args.command=="plan":
            source = new_source(args.source)
            clips, coverage = from_srt(args.srt,source["durationMs"]) if args.srt else ([], None)
            write_new_plan(args.output,plan_doc(source,clips))
            result={"plan":str(args.output),"pending":len(clips),"sha256":source["sha256"]}
            if coverage is not None:
                result["srtCoverage"] = coverage
        elif args.command=="review":
            result=plan_doc(*load_plan(args.plan))
        elif args.command=="add":
            source, clips = load_plan(args.plan)
            required(ID.fullmatch(args.clip_id) and not any(c["id"]==args.clip_id for c in clips), "Invalid or duplicate clip ID.")
            required(len(clips)<100 and 0<=args.in_ms<args.out_ms<=source["durationMs"]
                     and args.out_ms-args.in_ms>=250, "Invalid range or too many clips.")
            item={"id":args.clip_id,"inMs":args.in_ms,"outMs":args.out_ms,"title":text(args.title,100,"title",True),
                  "note":text(args.note,1000,"note"),"status":"pending","profile":args.profile}
            write_new_plan(args.output,plan_doc(source,[*clips,item]))
            result={"plan":str(args.output),"clip":args.clip_id,"status":"pending"}
        elif args.command=="preview":
            result=preview(args.plan,args.source,args.clip_id,args.output,args.max_seconds)
        elif args.command=="decide":
            source, clips = load_plan(args.plan)
            c = choose(clips,args.clip_id)
            if args.decision=="approve":
                required(args.confirmed_by_user,"Approval requires explicit human confirmation for this source and range.")
            verified = verify_source(source,args.source)
            required(c["outMs"]<=verified["durationMs"],"Clip exceeds the probed duration.")
            c["status"] = {"approve":"approved","hold":"held","reset":"pending"}[args.decision]
            write_new_plan(args.output,plan_doc(source,clips))
            result={"plan":str(args.output),"clip":c["id"],"status":c["status"]}
        else:
            records = render(args.plan,args.source,args.output,args.allow_unverified_source)
            result={"status":"rendered","clips":len(records),"manifest":str(args.output/"manifest.json")}
    except (ValueError, OSError, TypeError) as error:
        print(f"CutRelay: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result,ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
