"""Offline synthetic media regression for source binding and review eligibility."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
fixture = json.loads((root / "examples/demo-plan.json").read_text())
url = (root / "index.html").as_uri()


def make_media(temp, take, color):
    path = temp / take / "lesson.webm"
    path.parent.mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color={color}:s=240x160:r=12:d=3",
                    "-c:v", "libvpx-vp9", "-threads", "2", str(path)], check=True)
    return path


def blob_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


with TemporaryDirectory() as folder, sync_playwright() as p:
    temp = Path(folder)
    a, b = make_media(temp, "a", "red"), make_media(temp, "b", "blue")
    goal = max(f.stat().st_size for f in (a, b)) + 10
    for f in (a, b):
        dat = f.read_bytes()
        extra = goal-len(dat)-3
        f.write_bytes(dat+bytes((0xEC,0x40|(extra>>8),extra&255))+bytes(extra))
        dur = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                       "-of", "csv=p=0", str(f)], text=True)
        assert float(dur) == 3.0
    assert a.stat().st_size == b.stat().st_size == goal and blob_hash(a) != blob_hash(b)
    clip = {**fixture["clips"][0], "inMs": 500, "outMs": 2000}
    held = {**fixture["clips"][2], "inMs": 2100, "outMs": 2700}
    legacy = {"version":1,"source":{"name":"lesson.webm","bytes":goal,"durationMs":3000},"clips":[clip,held]}
    checked = {**legacy, "source":{**legacy["source"],"sha256":blob_hash(a)}}
    executable = os.environ.get("CHROMIUM_PATH")
    browser = p.chromium.launch(**({"executable_path":executable} if executable else {}))
    for width in (1440,390):
        page = browser.new_page(viewport={"width":width,"height":840}, accept_downloads=True)

        def load(plan):
            page.locator("#importFile").set_input_files({"name":"plan.json","mimeType":"application/json",
                                                        "buffer":json.dumps(plan).encode()})
            expect(page.locator("#status")).to_contain_text("已导入清单")

        def export():
            with page.expect_download() as d:
                page.locator("#save").click()
            return json.loads(Path(d.value.path()).read_text())

        def handle_dialog(dialog):
            if "配对" in dialog.message or "关联" in dialog.message or "无法核验内容" in dialog.message:
                dialog.accept() if accept_pair else dialog.dismiss()
            else:
                dialog.accept()

        accept_pair = False
        page.on("dialog",handle_dialog)
        page.goto(url)
        load(legacy)
        page.locator("#videoFile").set_input_files(b)
        expect(page.locator("#status")).to_contain_text("未绑定")
        expect(page.locator("#approve")).to_be_disabled()
        assert export() == legacy

        accept_pair = True
        page.locator("#videoFile").set_input_files(b)
        expect(page.locator("#status")).to_contain_text("旧审批已退回待审")
        expect(page.locator("#sourceMeta")).to_contain_text("已记录当前文件指纹")
        expect(page.locator("#ready")).to_have_text("0")
        expect(page.locator("#writeHandoff")).to_be_disabled()
        paused = export()
        assert paused["source"]["sha256"] == blob_hash(b)
        assert paused["clips"] == [{**clip,"status":"pending"},held]
        pending_path = temp / f"pending-{width}.json"
        pending_path.write_text(json.dumps(paused))
        output = temp / f"not-rendered-{width}"
        result = subprocess.run(["python3", "cutrelay.py", "render", str(pending_path), str(b), "-o", str(output)],
                                cwd=root, capture_output=True, text=True)
        assert result.returncode == 2 and not output.exists()
        page.locator("#approve").click()
        expect(page.locator("#ready")).to_have_text("1")

        load(checked)
        page.locator("#videoFile").set_input_files(a)
        expect(page.locator("#sourceMeta")).to_contain_text("已核验文件")
        expect(page.locator("#ready")).to_have_text("1")
        page.locator("#videoFile").set_input_files(b)
        expect(page.locator("#status")).to_contain_text("已打开新素材")
        expect(page.locator("#ready")).to_have_text("0")

        page.add_init_script("Object.defineProperty(crypto,'subtle',{get:()=>undefined})")
        page.reload()
        load(checked)
        page.locator("#videoFile").set_input_files(b)
        expect(page.locator("#sourceMeta")).to_contain_text("未核验原片")
        expect(page.locator("#play")).to_be_enabled()
        expect(page.locator("#approve")).to_be_disabled()
        assert export() == checked
        page.close()
    browser.close()
print("Verified source pairing, paused approvals, exact match and no-Web-Crypto fallback")
