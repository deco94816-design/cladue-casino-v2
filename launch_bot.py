#!/usr/bin/env python
"""Deprecated launcher — kept for backward compatibility.

The bot is now started via the package entrypoint. Use either:

    python -m optimus      # canonical
    python run.py          # with a dependency pre-flight check

This shim simply forwards to ``run.py`` so existing scripts keep working.
"""

import runpy
import sys

if __name__ == "__main__":
    print("[launch_bot.py is deprecated — use `python -m optimus`]")
    sys.argv = ["run.py"]
    runpy.run_path("run.py", run_name="__main__")
