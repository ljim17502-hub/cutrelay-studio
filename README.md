# CutRelay · Agent 视频切片 Skill

**给 Codex、Claude Code 等 Agent 用的本地剪辑流程。** 输入视频和可选 SRT，输出待审切片建议。你确认哪几段，Agent 就只渲染那几段。新版不包含网页工作台，不上传素材、不代发。

[English](README.en.md) · [Skill 说明](skills/cutrelay/SKILL.md)

## 安装

把 [`skills/cutrelay/`](skills/cutrelay/) 整个目录复制到 Agent 的 Skills 目录。CLI 随 Skill 一起安装，无需额外克隆仓库。环境需要 Python 3.9+、FFmpeg（含 libx264、AAC）和 FFprobe。

可直接对 Agent 说：

> 用 CutRelay 检查我给的本地视频和 SRT。先列片段、起止时间和保留理由，给我预览。等我逐条确认，再本地出片。不要上传或发布。

## 第一次使用：让 Codex 生成待审预览

需要 Python 3.9+、FFmpeg（含 libx264、AAC）、FFprobe、Git 和 curl。在 macOS/Linux 的 Shell 中，从没有 `cutrelay-demo` 子目录的地方运行下面命令。它下载固定版本及随附的合成素材，并把完整 Skill 放到示例项目的 Codex Skills 目录。这一步不调用模型、不上传视频，也不创建切片方案或预览。

```sh
(
  set -eu
  if [ -e cutrelay-demo ] || [ -L cutrelay-demo ]; then
    printf '%s\n' 'cutrelay-demo 已存在，请换一个上级目录。' >&2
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

把 `cutrelay-demo/` 作为工作目录新开 Codex 会话（在原终端先运行 `cd cutrelay-demo`），不要从上一级目录启动。可以直接发：

> 请运行已安装的 CutRelay Skill 脚本，用当前目录的 `demo.webm`、`demo.srt`，生成切片方案 `agent-plan.json`，并把第一段的待审预览保存为 `agent-preview.mp4`。不要审批或交付成片。

打开 `cutrelay-demo/agent-preview.mp4` 检查预览。刚装完还没有这些文件；如果 Codex 没生成它们，不算 Agent 试跑成功。请确认运行的是 `.agents/skills/cutrelay/scripts/cutrelay.py`，而不是让 Codex 直接调用 FFmpeg。SRT 提供切片时间码，字幕不会加到预览里。

### 可选：不启动 Codex，直接验证 CLI

这一步单独生成 `plan.json` 和 `preview.mp4`，方便区分是 Agent 没调用，还是本地视频工具有问题。在 `cutrelay-demo/` 的上一级目录运行：

```sh
(
  set -eu
  cd cutrelay-demo
  cli=".agents/skills/cutrelay/scripts/cutrelay.py"
  python3 "$cli" plan demo.webm --srt demo.srt -o plan.json
  python3 "$cli" preview plan.json demo.webm clip-01 -o preview.mp4
)
```

打开 `cutrelay-demo/preview.mp4` 即可看第一段。预览不记录审批，也不生成正式交付目录。

### 可选：只用合成样例验证正式交付

先运行上面的 CLI 验证生成 `plan.json`，并确认要用合成素材出片后，再从 `cutrelay-demo/` 的上一级目录运行。真实项目必须先获得用户对原片和指定区间的明确确认。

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

可在无 SRT 时用 `add` 录入毫秒边界。正式交付含已通过片段的 MP4、SVG 封面草稿、Markdown 交接单和 JSON 清单。命令成功后输出 JSON；源文件、旧清单和已有输出目录不会被覆盖。`--confirmed-by-user` 是对已获得同意的显式记录，不替代人的判断。工具不会自动转写、判断选题质量或给平台发内容。

旧版导出的 v1 JSON 仍可读取。带 SHA-256 的计划必须匹配原片；若旧计划缺少哈希，建议从原片重新建计划并确认，不把旧审批自动带过去。

`python3 -m unittest discover -s tests` · [MIT](LICENSE)
