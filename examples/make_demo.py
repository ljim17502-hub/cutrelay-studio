"""Generate original synthetic media. Requires Pillow and FFmpeg; no input footage."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import hashlib
import json
import math
import os
import subprocess

root = Path(__file__).resolve().parents[1]
font = Path(os.environ.get("DEMO_FONT_DIR", "/usr/share/fonts/truetype/dejavu"))
def f(size, bold=False):
    return ImageFont.truetype(str(font / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)

def frame(t):
    im = Image.new("RGB", (960, 540), "#211b34")
    d = ImageDraw.Draw(im)
    for x in range(960):
        col = tuple(round(a+(b-a)*x/960) for a,b in zip((43,30,60),(104,46,82)))
        d.line((x,0,x,540), fill=col)
    for x in range(0,961,32):
        d.line((x,0,x,540), fill="#66435d")
    for y in range(0,541,32):
        d.line((0,y,960,y), fill="#66435d")
    d.rounded_rectangle((55,67,905,476), radius=20, fill="#1d1928", outline="#945f84", width=2)
    d.text((91,106), "CUTRELAY ORIGINAL   /   SYNTHETIC LESSON", font=f(13,True), fill="#ffc6ae")
    phases = [("01 / SELECT", "Find the", "moment.", "Start with a complete thought."),
              ("02 / REVIEW", "Keep the", "context.", "Check what came before and after."),
              ("03 / HANDOFF", "Hand off", "the cut.", "Deliver the range and the reason.")]
    i = min(2,int(t/8))
    tag, l1, l2, sub = phases[i]
    d.text((92,163), l1, font=f(54,True), fill="#faf0f6")
    d.text((92,229), l2, font=f(54,True), fill="#ff916c")
    d.text((94,320), sub, font=f(18), fill="#dcd0e7")
    d.text((94,403), tag, font=f(15,True), fill="#b6e9cf")
    d.rounded_rectangle((466,132,856,379), radius=14, fill="#322641", outline="#5e4b73", width=2)
    d.text((492,157), "SOURCE TIMELINE", font=f(14,True), fill="#e1cff6")
    for j,(offset,size,c) in enumerate(((0,95,"#b081e0"),(113,116,"#ff9874"),(246,82,"#9cdcb6"))):
        d.rounded_rectangle((494+offset,228,494+offset+size,271), radius=5, fill=c)
        d.text((506+offset,241), f"0{j+1}", font=f(13,True), fill="#231a2c")
    x = 494+int(t/24*328)
    d.line((x,204,x,305), fill="#fff4ec", width=2)
    d.ellipse((x-4,300,x+4,308), fill="#fff4ec")
    for j in range(27):
        y = round(8+14*abs(math.sin(j*.9+t*.5)))
        xx=496+j*12
        d.line((xx,335-y,xx,335+y), fill="#a28dab", width=2)
    return im

asset = root / "assets"
frame(2).save(asset / "poster.png", optimize=True)
out=asset/"demo.webm"
fproc = subprocess.Popen(["ffmpeg", "-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","960x540","-r","12","-i","-","-c:v","libvpx-vp9","-crf","37","-b:v","0","-pix_fmt","yuv420p","-threads","2",str(out)],stdin=subprocess.PIPE)
with fproc.stdin as stream:
    for n in range(24*12):
        stream.write(frame(n/12).tobytes())
if fproc.wait(): raise SystemExit("FFmpeg demo export failed")
source={"name":"demo.webm","bytes":out.stat().st_size,"durationMs":24000,"sha256":hashlib.sha256(out.read_bytes()).hexdigest()}
plan={"version":1,"source":source,"clips":[
    {"id":"opening-hook","inMs":1500,"outMs":6900,"title":"开头先说结论","note":"一句完整结论。交付时保留开头的停顿。","status":"approved","profile":"vertical"},
    {"id":"context-check","inMs":8300,"outMs":14700,"title":"前后文怎么保留","note":"核对剪口前后有没有省掉条件。","status":"pending","profile":"source"},
    {"id":"handoff-example","inMs":16400,"outMs":22600,"title":"交接时写下理由","note":"等听完前一段再决定是否单独成片。","status":"held","profile":"vertical"}]}
(root/"demo.js").write_text("window.CutRelayDemo = "+json.dumps(plan,ensure_ascii=False,separators=(",",":"))+";\n",encoding="utf-8")
(root/"examples/demo-plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
