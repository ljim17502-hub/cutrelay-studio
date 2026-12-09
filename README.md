# CutRelay · Agent 视频切片 Skill

**给 Codex、Claude Code 等 Agent 用的本地剪辑流程。** 输入视频和可选 SRT，输出待审切片建议。你确认哪几段，Agent 就只渲染那几段。新版不包含网页工作台，不上传素材、不代发。

[English](README.en.md) · [Skill 说明](skills/cutrelay/SKILL.md)

## 安装

把 [`skills/cutrelay/`](skills/cutrelay/) 整个目录复制到 Agent 的 Skills 目录。CLI 随 Skill 一起安装，无需额外克隆仓库。环境需要 Python 3.9+、FFmpeg（含 libx264、AAC）和 FFprobe。

可直接对 Agent 说：

> 用 CutRelay 检查我给的本地视频和 SRT。先列片段、起止时间和保留理由，给我预览。等我逐条确认，再本地出片。不要上传或发布。

## 第一次使用：生成本地预览

需要 Python 3.9+、FFmpeg（含 libx264、AAC）、FFprobe 和 curl。在 macOS/Linux 的 Shell 中，从没有 `cutrelay-demo` 子目录的地方运行下面命令。它下载固定版本及随附的合成素材，并把完整 Skill 放到示例项目的 Codex Skills 目录。不需要克隆仓库、调用模型或上传视频。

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

打开 `cutrelay-demo/preview.mp4` 即可看第一段。预览不记录审批，也不生成正式交付目录。

上面的命令直接调用 CLI，没有让 Agent 执行。要用 Codex 试一次，请把 `cutrelay-demo/` 作为工作目录新开会话（在原终端先运行 `cd cutrelay-demo`），不要从上一级目录启动。让 Codex 用示例视频和 SRT 生成一段**新的待审预览**，用不同的输出文件名，并停在审批前。

### 可选：只用合成样例验证正式交付

仅在确认要用上面的合成素材出片后运行。真实项目必须先获得用户对原片和指定区间的明确确认。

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

可在无 SRT 时用 `add` 录入毫秒边界。正式交付含已通过片段的 MP4、SVG 封面草稿、Markdown 交接单和 JSON 清单。命令成功后输出 JSON；源文件、旧清单和已有输出目录不会被覆盖。`--confirmed-by-user` 是对已获得同意的显式记录，不替代人的判断。工具不会自动转写、判断选题质量或给平台发内容。

旧版导出的 v1 JSON 仍可读取。带 SHA-256 的计划必须匹配原片；若旧计划缺少哈希，建议从原片重新建计划并确认，不把旧审批自动带过去。

`python3 -m unittest discover -s tests` · [MIT](LICENSE)
