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


def test_windows_driver_table_matches_pin():
    """docs/user/install-windows.md lists the pin of tools/install_driver.py."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("install_driver", REPO / "tools" / "install_driver.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    pin = mod.WIN_DRIVER
    page = (REPO / "docs" / "user" / "install-windows.md").read_text(encoding="utf-8")
    for label, value in [
        ("Version", pin["version"]),
        ("File", f"`{pin['file']}`"),
        ("SHA256", f"`{pin['sha256']}`"),
        ("Signer", pin["signer"]),
        ("Certificate thumbprint", f"`{pin['thumbprint']}`"),
    ]:
        assert f"| {label} | {value} |" in page, f"driver table row {label!r} differs from tools/install_driver.py"
