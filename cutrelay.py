#!/usr/bin/env python3
"""Compatibility entry point; the installable Skill contains CutRelay's single implementation."""
from skills.cutrelay.scripts.cutrelay import *  # noqa: F403

if __name__ == "__main__":
    raise SystemExit(main())  # noqa: F405
