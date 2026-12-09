# CutRelay · video clipping Skill for coding agents

An installable, local workflow for turning supplied timing or an existing SRT into reviewable clip ranges. Only explicitly approved ranges are rendered. No web UI, transcription, upload, or posting.

Copy the entire [`skills/cutrelay/`](skills/cutrelay/) directory into the agent's Skills location. It includes the single CLI implementation and does not depend on a checkout. Requires Python 3.9+, FFmpeg (libx264 and AAC), and FFprobe. The preview below works without a Git checkout.

## First run: create a local preview

Requires Python 3.9+, FFmpeg with libx264 and AAC, FFprobe, and curl. In a macOS/Linux shell, start in a directory without a `cutrelay-demo` subdirectory. This downloads one pinned version and its synthetic samples, then copies the complete Skill into the sample project's Codex Skills directory. No Git clone, model call, or video upload is needed.

```sh
(
  set -eu
  mkdir cutrelay-demo
  cd cutrelay-demo
  rev=f0d53ffca482494c26d4b5bd228801f4c51005f1
  curl -fLsS "https://codeload.github.com/ljim17502-hub/cutrelay-studio/zip/$rev" -o source.zip
  python3 -m zipfile -e source.zip source
  src="source/cutrelay-studio-$rev"
  mkdir -p .agents/skills
  cp -R "$src/skills/cutrelay" .agents/skills/
  cli=".agents/skills/cutrelay/scripts/cutrelay.py"
  python3 "$cli" doctor
  python3 "$cli" plan "$src/assets/demo.webm" --srt "$src/examples/demo.srt" -o plan.json
  python3 "$cli" preview plan.json "$src/assets/demo.webm" clip-01 -o preview.mp4
)
```

Open `cutrelay-demo/preview.mp4` to see the first clip. This does not record approval or create a final delivery directory.

The commands above run the CLI directly. To try it with Codex, start a fresh session with `cutrelay-demo/` as its working directory (`cd cutrelay-demo` in your original terminal), not the parent directory. Ask Codex to use the sample video and SRT to create a **new pending preview** at a different output path, then stop before approval.

### Optional: test final handoff with the synthetic sample

Run this only after deciding to render that synthetic sample. For real work, obtain explicit user approval of the exact source and range first.

```sh
(
  set -eu
  cd cutrelay-demo
  rev=f0d53ffca482494c26d4b5bd228801f4c51005f1
  media="source/cutrelay-studio-$rev/assets/demo.webm"
  cli=".agents/skills/cutrelay/scripts/cutrelay.py"
  python3 "$cli" decide plan.json "$media" clip-01 --decision approve --confirmed-by-user -o approved.json
  python3 "$cli" render approved.json "$media" -o delivery
)
```

Create a source-bound plan with `plan`, add proposed ranges with `add`, inspect with `review`, and make optional preview MP4s with `preview`. Only after explicit user approval use `decide`, then `render`. Command results are JSON. The CLI does not overwrite media, existing plans, or existing output directories. The confirmation flag records a decision; it is not authentication. Previous v1 plans are still readable.

[Agent instructions](skills/cutrelay/SKILL.md) · [MIT](LICENSE)
