---
name: cutrelay
description: Prepare and review local video clip ranges with CutRelay Studio. Use when the user wants cut candidates from an existing timestamped transcript or wants to render an approved CutRelay plan. Not for transcribing or posting video.
---

# CutRelay handoff

1. Treat the source file as read-only. Use SRT from that exact file if provided; do not invent timestamps, transcript quotes, or semantic quality signals. If source identity or timebase is unknown, identify the missing evidence instead of pairing by name alone.
2. Propose bounds and a short reason for each cut. Prefer complete thoughts with enough context to stand on their own. Keep new items pending. Use the workspace's seek/preview to help the user check boundaries.
3. Only render records explicitly approved by the reviewer for the current cut and source. Changes to title, boundaries, profile or handoff content need renewed approval. The browser exports a v1 JSON plan; do not reinterpret a draft status as approved.
4. From the repository, run `python3 cutrelay.py render PLAN SOURCE -o NEW_DIR` with a fresh local destination. Investigate mismatch rather than bypassing it. Use the unverified-source option only after the operator has paired the source manually and there is no hash in the plan.
5. Use the generated manifest and verify the resulting files before reporting them. Distinguish a clip list, an MP4 deliverable, and an external publication. Do not claim the latter or open social accounts on the user's behalf. Cover SVG is a draft, not a checked platform asset.
