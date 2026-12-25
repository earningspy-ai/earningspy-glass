"""Check that a built wheel holds only what a client may get, before it is published.

    python tools/check_wheel.py dist/

One wheel, pure Python, holding the package's code, its invented sample data and its metadata. Anything else (notes,
config, a stray file) fails. The pull-request checks and the release run this same file, so a new file the package
should ship is caught when it is added, not at release time.
"""
from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

ALLOWED = re.compile(r"^(earningspy_glass/([A-Za-z0-9_]+\.py|sample(_signals)?\.json)"
                     r"|earningspy_glass-[^/]+\.dist-info/.+)$")


def problems(folder: Path) -> list[str]:
    """What is wrong with the wheel in ``folder``: an empty list when it may ship."""
    wheels = sorted(folder.glob("*.whl"))
    if len(wheels) != 1:
        return [f"expected exactly one wheel in {folder}, found {len(wheels)}"]
    wheel = wheels[0]
    if not wheel.name.endswith("-py3-none-any.whl"):
        return [f"not a pure-Python wheel: {wheel.name}"]
    names = zipfile.ZipFile(wheel).namelist()
    found = [] if "earningspy_glass/__init__.py" in names else ["no code in the wheel"]
    return found + [f"the wheel ships a file clients should not get: {n}" for n in names if not ALLOWED.match(n)]


if __name__ == "__main__":
    wrong = problems(Path(sys.argv[1]))
    for line in wrong:
        print(f"::error::{line}")
    sys.exit(1 if wrong else 0)
