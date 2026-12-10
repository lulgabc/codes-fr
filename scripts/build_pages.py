"""Build and verify the standalone GitHub Pages static bundle (site/) from dashboard/static/."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil


REQUIRED_FILES = [
    "index.html",
    "styles.css",
    "app.js",
    "atlas3d.js",
    "data.json",
    "vendor/three.bundle.min.js",
    "vendor/THREE-LICENSE.txt",
]

REDIRECT_3D_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Codes-FR 3D Atlas (Three.js)</title>
  <meta http-equiv="refresh" content="0; url=./index.html#atlas">
</head>
<body>
  <p>Opening the <a href="./index.html#atlas">Codes-FR 3D Legal Atlas</a>...</p>
  <script>location.replace("./index.html#atlas");</script>
</body>
</html>
"""


def build_pages(root: Path, out_dir: Path) -> dict:
    src_dir = root / "dashboard" / "static"
    for rel in REQUIRED_FILES:
        p = src_dir / rel
        if not p.exists():
            raise FileNotFoundError(f"Missing required static asset: {p}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(src_dir, out_dir)
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    (out_dir / "3d.html").write_text(REDIRECT_3D_HTML, encoding="utf-8")

    # Verify relative asset references and zero root-absolute URLs in deployed HTML/JS
    idx_html = (out_dir / "index.html").read_text(encoding="utf-8")
    for forbidden in ('"/styles.css"', '"/app.js"', '"/data.json"', '"/api/'):
        assert forbidden not in idx_html, f"Absolute root path {forbidden} found in site/index.html"

    app_js = (out_dir / "app.js").read_text(encoding="utf-8")
    for forbidden in ('fetch("/data.json"', 'fetch("/api/', 'fetch(`/api/'):
        assert forbidden not in app_js, f"Absolute root fetch {forbidden} found in site/app.js"

    for attr_val in re.findall(r'(?:src|href)="(\./[^"]+)"', idx_html):
        target = attr_val.split("#", 1)[0].split("?", 1)[0].removeprefix("./")
        assert (out_dir / target).exists(), f"Missing target referenced in index.html: {attr_val}"

    # Verify every capitalized constructor (`new Foo(`) in atlas3d.js is imported or locally declared
    atlas_js = (out_dir / "atlas3d.js").read_text(encoding="utf-8")
    imported_syms: set[str] = set()
    for block in re.findall(r"import\s*\{([^}]+)\}\s*from", atlas_js):
        for sym in block.split(","):
            s = sym.strip()
            if s:
                imported_syms.add(s)
    local_funcs = set(re.findall(r"\bfunction\s+([A-Z][A-Za-z0-9_]*)\b", atlas_js))
    builtins = {"Float32Array", "Set", "Map", "IntersectionObserver", "ResizeObserver", "Error"}
    used_ctors = set(re.findall(r"\bnew\s+([A-Z][A-Za-z0-9_]*)\b", atlas_js))
    missing_ctors = sorted(used_ctors - imported_syms - local_funcs - builtins)
    assert not missing_ctors, f"Unimported constructors in atlas3d.js: {missing_ctors}"

    data = json.loads((out_dir / "data.json").read_text(encoding="utf-8"))
    galaxy = data.get("atlas_3d", {}).get("galaxy", {})
    nodes = galaxy.get("nodes", [])
    edges = galaxy.get("edges", [])
    witnesses = data.get("atlas_3d", {}).get("witnesses", [])
    assert len(nodes) == 77, f"Expected 77 3D galaxy nodes, got {len(nodes)}"
    assert len(edges) >= 100, f"Expected >= 100 cross-code 3D edges, got {len(edges)}"
    assert len(witnesses) >= 6, f"Expected >= 6 3D theorem witnesses, got {len(witnesses)}"

    total_kb = round(sum(p.stat().st_size for p in out_dir.rglob("*") if p.is_file()) / 1024.0, 1)
    return {
        "out_dir": str(out_dir),
        "total_kb": total_kb,
        "galaxy_nodes": len(nodes),
        "galaxy_edges": len(edges),
        "witnesses": len(witnesses),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build standalone GitHub Pages static site into site/.")
    parser.add_argument("--out", type=Path, default=None, help="Output directory (defaults to repo/site)")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    out_dir = args.out if args.out is not None else root / "site"
    print(json.dumps(build_pages(root, out_dir), indent=2))


if __name__ == "__main__":
    main()
