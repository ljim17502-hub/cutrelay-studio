# CutRelay Studio

A local workbench for reviewing ranges in a long video and handing the approved cuts to an editor. [Try it online](https://ljim17502-hub.github.io/cutrelay-studio/) or open `index.html` to review the synthetic fixture. Rendering is local. Select a local video, add timestamp ranges manually or seed them from UTF-8 SRT, review boundaries and notes, and export the plan before closing. Saving an edit returns a reviewed clip to pending.

Render the approved fixture with Python 3.9+ and FFmpeg/FFprobe with libx264:

```sh
python3 cutrelay.py render examples/demo-plan.json assets/demo.webm -o delivery
```

The output contains MP4 clips, SVG cover drafts, a Markdown handoff, and a manifest. No cloud upload, model transcription, subtitle burn-in, automatic publishing or accounts. When a SHA-256 is present, known mismatches always fail. An identity without that hash requires manual check and explicit opt-in. Manually rebinding an old hashless plan pauses inherited approvals; if the plan has a hash the browser cannot verify, manual preview is allowed but new approvals are disabled. Vertical output fits the whole picture into a 1080×1920 canvas using padding. For the agent workflow see [SKILL.md](skills/cutrelay/SKILL.md). [MIT](LICENSE).
