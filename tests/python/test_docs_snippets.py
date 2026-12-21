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


def test_org_urls_agree():
    """The GitHub org is TBC: mkdocs.yml repo_url, docs/_links.md and README.md must agree."""
    mk = (REPO / "mkdocs.yml").read_text(encoding="utf-8")
    repo_url = re.search(r"^repo_url:\s*(\S+)", mk, re.M).group(1).rstrip("/")
    links = (REPO / "docs" / "_links.md").read_text(encoding="utf-8")
    releases = re.search(r"^\[releases page\]:\s*(\S+)", links, re.M).group(1)
    assert releases == f"{repo_url}/releases/latest"
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    for url in re.findall(r"https://github\.com/[\w.-]+/zwo-asi-microscopy[\w/.-]*", readme):
        assert url.startswith(repo_url), f"README URL {url} does not match repo_url {repo_url}"


def test_readme_site_links_point_at_pages():
    """README links into the rendered docs site; each must map to a docs/ page."""
    mk = (REPO / "mkdocs.yml").read_text(encoding="utf-8")
    site = re.search(r"^site_url:\s*(\S+)", mk, re.M).group(1).rstrip("/") + "/"
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    pages = re.findall(re.escape(site) + r"([\w/.-]+)\.html", readme)
    assert pages, "README has no links into the docs site"
    for page in pages:
        assert (REPO / "docs" / f"{page}.md").is_file(), f"README links to {page}.html but docs/{page}.md is missing"


def test_python_api_page_lists_every_property(core) -> None:
    """docs/dev/python/api.md is the one home of the property table: no property missing."""
    page = (REPO / "docs" / "dev" / "python" / "api.md").read_text(encoding="utf-8")
    missing = [p for p in core.getDevicePropertyNames("Camera") if f"`{p}`" not in page]
    # names written as a group ("`TransposeMirrorX/Y`") count too
    missing = [p for p in missing if not (p.startswith("TransposeMirror") and "TransposeMirrorX/Y" in page)]
    assert not missing, f"add to docs/dev/python/api.md: {missing}"


def _public_cpp_names(header: str) -> set[str]:
    """Functions, types and constants declared public in zwo/camera.hpp."""
    text = re.sub(r"//.*", "", header)
    head, camera = text.split("class Camera {", 1)
    text = head + "class Camera {" + camera.split("private:", 1)[0]  # without Camera's private members
    names = set(re.findall(r"(?<![.:\w])([a-z_][a-z0-9_]*)\s*\(", text))  # not x.load( or std::f(
    names |= set(re.findall(r"\b(?:struct|class|enum class)\s+(\w+)", text))
    names |= set(re.findall(r"\busing\s+(\w+)\s*=", text))
    names |= set(re.findall(r"\bconstexpr\s+int\s+(\w+)", text))
    keywords = {"if", "for", "while", "return", "sizeof", "operator", "noexcept", "explicit", "const",
                "static_cast", "decltype", "bool", "void"}
    return names - keywords


def test_cpp_api_page_lists_every_public_name() -> None:
    """docs/dev/cpp/api.md covers every public function and type of camera.hpp (drift check)."""
    header = (REPO / "src" / "core" / "include" / "zwo" / "camera.hpp").read_text(encoding="utf-8")
    page = (REPO / "docs" / "dev" / "cpp" / "api.md").read_text(encoding="utf-8")
    names = _public_cpp_names(header)
    assert {"snap", "start_video", "serial_number", "Roi", "FrameCallback", "kWidthMultiple"} <= names
    missing = sorted(n for n in names if not re.search(rf"`[^`\n]*\b{n}\b[^`\n]*`", page))
    assert not missing, f"add to docs/dev/cpp/api.md: {missing}"
