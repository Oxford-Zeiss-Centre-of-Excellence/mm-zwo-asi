# SPDX-License-Identifier: BSD-3-Clause
"""README.md cannot include snippets, so its quickstart block is a copy of
the `snap` section of examples/quickstart.py. Keep them identical."""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _section(text: str, name: str) -> str:
    m = re.search(rf"# --8<-- \[start:{name}\]\n(.*?)# --8<-- \[end:{name}\]\n", text, re.S)
    assert m, f"section {name!r} missing in examples/quickstart.py"
    return re.sub(r"^# --8<-- \[(start|end):\w+\]\n", "", m.group(1), flags=re.M)


def test_readme_quickstart_matches_example():
    snap = _section((REPO / "examples" / "quickstart.py").read_text(encoding="utf-8"), "snap")
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```python\n(.*?)```", readme, re.S)
    assert snap in blocks, "README.md quickstart differs from examples/quickstart.py:snap - copy it again"


def test_docs_include_the_example_sections():
    assert '--8<-- "examples/quickstart.py:snap"' in (REPO / "docs" / "index.md").read_text(encoding="utf-8")
    assert '--8<-- "examples/quickstart.py:quickstart"' in (REPO / "docs" / "user" / "pymmcore-plus.md").read_text(encoding="utf-8")
