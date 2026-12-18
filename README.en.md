# CutRelay · video clipping Skill for coding agents

An installable, local workflow for turning supplied timing or an existing SRT into reviewable clip ranges. Only explicitly approved ranges are rendered. No web UI, transcription, upload, or posting.

Copy the entire [`skills/cutrelay/`](skills/cutrelay/) directory into the agent's Skills location. It includes the single CLI implementation and does not depend on a checkout. Requires Python 3.9+, FFmpeg (libx264 and AAC), and FFprobe. The quick start below works without a Git checkout.

## First run: create a pending preview with Codex

Requires Python 3.9+, FFmpeg with libx264 and AAC, FFprobe, Git, and curl. In a macOS/Linux shell, start in a directory without a `cutrelay-demo` subdirectory. This downloads one pinned version and its synthetic samples, then copies the complete Skill into the sample project's Codex Skills directory. This step does not call a model, upload video, or create a plan or preview.

```sh
(
  set -eu
  if [ -e cutrelay-demo ] || [ -L cutrelay-demo ]; then
    printf '%s\n' 'cutrelay-demo already exists; choose a different parent directory.' >&2
    exit 1
  fi
  rev=f0d53ffca482494c26d4b5bd228801f4c51005f1
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  curl -fLsS "https://codeload.github.com/ljim17502-hub/cutrelay-studio/zip/$rev" -o "$tmp/source.zip"
  python3 -m zipfile -e "$tmp/source.zip" "$tmp/source"
  src="$tmp/source/cutrelay-studio-$rev"
  python3 "$src/skills/cutrelay/scripts/cutrelay.py" doctor
  mkdir cutrelay-demo
  cd cutrelay-demo
  git init -q
  mkdir -p .agents/skills
  cp -R "$src/skills/cutrelay" .agents/skills/
  cp "$src/assets/demo.webm" "$src/examples/demo.srt" .
)
```

Start a fresh Codex session with `cutrelay-demo/` as its working directory (`cd cutrelay-demo` in your original terminal), not its parent. Try this prompt:

> Use the installed CutRelay script with local `demo.webm` and `demo.srt`. Create `agent-plan.json` and save the first clip as a pending review preview named `agent-preview.mp4`. Do not approve or render a final delivery.

Open `cutrelay-demo/agent-preview.mp4` to check the clip. Setup does not create these files; the Agent trial only succeeds if Codex generates them by invoking the installed `.agents/skills/cutrelay/scripts/cutrelay.py`, not by calling FFmpeg directly. The SRT supplies cut timings; its subtitles are not burned into the preview.

### Optional: check the CLI without Codex

This produces separate `plan.json` and `preview.mp4` files. Use it to tell an Agent invocation issue from a local video-tool issue. Run from the parent of `cutrelay-demo/`:

```sh
(
  set -eu
  cd cutrelay-demo
  cli=".agents/skills/cutrelay/scripts/cutrelay.py"
  python3 "$cli" plan demo.webm --srt demo.srt -o plan.json
  python3 "$cli" preview plan.json demo.webm clip-01 -o preview.mp4
)
```

Open `cutrelay-demo/preview.mp4` to see the first clip. This does not record approval or create a final delivery directory.

### Optional: test final handoff with the synthetic sample

First make `plan.json` with the optional CLI check. Run from the parent of `cutrelay-demo/` only after deciding to render the synthetic sample. For real work, obtain explicit user approval of the exact source and range first.

```sh
(
  set -eu
  cd cutrelay-demo
  media="demo.webm"
  cli=".agents/skills/cutrelay/scripts/cutrelay.py"
  python3 "$cli" decide plan.json "$media" clip-01 --decision approve --confirmed-by-user -o approved.json
  python3 "$cli" render approved.json "$media" -o delivery
)
```

Create a source-bound plan with `plan`, add proposed ranges with `add`, inspect with `review`, and make optional preview MP4s with `preview`. Only after explicit user approval use `decide`, then `render`. Command results are JSON. The CLI does not overwrite media, existing plans, or existing output directories. The confirmation flag records a decision; it is not authentication. Previous v1 plans are still readable.

[Agent instructions](skills/cutrelay/SKILL.md) · [MIT](LICENSE)
