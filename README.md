# CutRelay Studio · 剪辑交接台

把长视频审成一批可执行的切片任务，而不是把一份没核实的计划当成发布结果。

[在线试用](https://ljim17502-hub.github.io/cutrelay-studio/) · [英文说明](README.en.md) · [审片指南](guide.html) · [Agent Skill](skills/cutrelay/SKILL.md)

![CutRelay Studio：片段时间轴、审阅面板与交付区](assets/workbench.jpg)

## 两分钟试用

1. [在线打开工作台](https://ljim17502-hub.github.io/cutrelay-studio/)；也可下载并解压仓库，从浏览器打开 `index.html`。或者在项目目录运行 `python3 -m http.server 8765 --bind 127.0.0.1`，打开本机的 8765 端口。
2. 在合成样片上选候选、播放片段，改入点、出点或备注。保存调整会把已审核片段退回待审。
3. 导出 JSON 清单。需要真实成片时，用下方命令；只要交接文档时，直接导出 Markdown。

也能加载自己的本地视频：手动标记切点，或导入同源 UTF-8 SRT，按时间窗口生成待审片段。这个规则不负责选题、转写或判断语义质量。网页不上传文件，不登录平台；关闭前请导出清单，未保存进度不会永久保留。

## 本地生成交付包

Python 3.9+；FFmpeg 和 FFprobe（需要 libx264 和 AAC 编码器）。先用随仓库提供的纯合成样例：

```sh
python3 cutrelay.py render examples/demo-plan.json assets/demo.webm -o delivery
```

通过项会产出 H.264 MP4、SVG 封面草稿、Markdown 交接单与 JSON 清单，不会覆盖已有目录。保留原比例或选 1080×1920 留边；不自动裁主体，不烧录字幕。建议交付前回放核对首尾、声音及目标平台要求。

清单有 SHA-256 时，文件身份不一致就拒绝渲染。浏览器可在支持 Web Crypto 时为 128 MiB 及以下的视频计算哈希；大文件或无 Web Crypto 时仅能核对元数据，需要人工确认，并在 CLI 显式加 `--allow-unverified-source`。这个参数不绕过已知哈希不匹配。旧清单只靠文件名、大小、时长手工关联时，原审批会退回待审；有预期哈希但浏览器无法核验时，可以预览，不能新通过片段。

## 配合 Agent

把 `skills/cutrelay/` 安装到 Agent 支持的 Skills 目录，再让它读使用指南。候选是建议；渲染只读人工通过项。任何代发、定时、账号操作都不在本项目范围。了解 [设计和验证](DESIGN.md)。

```sh
node --test tests/core.test.cjs
python3 -m unittest discover -s tests
```

[MIT](LICENSE) · 合成视频和演示数据均为本项目制作。
