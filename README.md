# CutRelay · Agent 视频切片 Skill

**给 Codex、Claude Code 等 Agent 用的本地剪辑流程。** 输入视频和可选 SRT，输出待审切片建议。你确认哪几段，Agent 就只渲染那几段。新版不包含网页工作台，不上传素材、不代发。

[English](README.en.md) · [Skill 说明](skills/cutrelay/SKILL.md)

## 安装

把 [`skills/cutrelay/`](skills/cutrelay/) 整个目录复制到 Agent 的 Skills 目录。CLI 随 Skill 一起安装，无需额外克隆仓库。环境需要 Python 3.9+、FFmpeg（含 libx264、AAC）和 FFprobe。

可直接对 Agent 说：

> 用 CutRelay 检查我给的本地视频和 SRT。先列片段、起止时间和保留理由，给我预览。等我逐条确认，再本地出片。不要上传或发布。

## 用合成样例跑一遍

下面仅为已许可的合成样例；实际项目中请在用户确认后才记录 `approve`。

```sh
python3 cutrelay.py doctor
python3 cutrelay.py plan assets/demo.webm --srt examples/demo.srt -o sample.local.json
python3 cutrelay.py review sample.local.json
python3 cutrelay.py preview sample.local.json assets/demo.webm clip-01 -o preview.mp4
python3 cutrelay.py decide sample.local.json assets/demo.webm clip-01 --decision approve --confirmed-by-user -o approved.local.json
python3 cutrelay.py render approved.local.json assets/demo.webm -o delivery
```

可在无 SRT 时用 `add` 录入毫秒边界。正式交付含已通过片段的 MP4、SVG 封面草稿、Markdown 交接单和 JSON 清单。命令成功后输出 JSON。有 SRT 时，`plan` 的输出会报告是否有可用分组因最多返回 12 个可用分组而被省略（`srtCoverage.partial`）、省略数量、首个省略区间和已返回候选的起止边界。另有 `srtCoverage.sourceBounds` 统计因素材时长截短的非空字幕，以及从素材结束处或更晚开始而丢弃的非空字幕。边界不是连续覆盖，也不证明字幕和素材匹配；这些信息只出现在该命令的输出中，不改变计划文件。源文件、旧清单和已有输出目录不会被覆盖。`--confirmed-by-user` 是对已获得同意的显式记录，不替代人的判断。工具不会自动转写、判断选题质量或给平台发内容。

旧版导出的 v1 JSON 仍可读取。带 SHA-256 的计划必须匹配原片；若旧计划缺少哈希，建议从原片重新建计划并确认，不把旧审批自动带过去。

`python3 -m unittest discover -s tests` · [MIT](LICENSE)
