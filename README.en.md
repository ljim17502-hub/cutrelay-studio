# CutRelay · video clipping Skill for coding agents

An installable, local workflow for turning supplied timing or an existing SRT into reviewable clip ranges. Only explicitly approved ranges are rendered. No web UI, transcription, upload, or posting.

Copy the entire [`skills/cutrelay/`](skills/cutrelay/) directory into the agent's Skills location. It includes the single CLI implementation and does not depend on a checkout. Requires Python 3.9+, FFmpeg (libx264 and AAC), and FFprobe. From the repository, `python3 cutrelay.py doctor` checks prerequisites. The [Chinese README](README.md#用合成样例跑一遍) includes an end-to-end synthetic example.

Create a source-bound plan with `plan`, add proposed ranges with `add`, inspect with `review`, and make optional preview MP4s with `preview`. Only after explicit user approval use `decide`, then `render`. Command results are JSON. With an SRT, the `plan` summary includes `srtCoverage`: whether the limit of 12 usable groups omitted later eligible groups, how many, the first omitted interval and the bounds of the returned clips. Separately, `srtCoverage.sourceBounds` counts non-empty cues with their ends clamped to the media duration and cues omitted because they start at or after that duration. Bounds do not imply continuous coverage or prove that the SRT matches the media. The saved plan format is unchanged. The CLI does not overwrite media, existing plans, or existing output directories. The confirmation flag records a decision; it is not authentication. Previous v1 plans are still readable.

[Agent instructions](skills/cutrelay/SKILL.md) · [MIT](LICENSE)
