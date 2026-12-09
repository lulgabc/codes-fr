"""Generic CLI running end-to-end bill HTML download/parsing and Soufflé L1/L2/L3 CI."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import urllib.request

from bills.check_patch import render_summary_markdown, run_patch_ci
from bills.parse_bill import extract_dispositif_articles, parse_bill_slice, write_slice_text


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_bill_ci_cli(
    *,
    html_path: Path | None = None,
    url: str | None = None,
    download_dir: Path = Path("bills/raw"),
    bill_id: str | None = None,
    articles: list[str] | None = None,
    all_articles: bool = False,
    duckdb_path: Path = Path("data/snapshot.duckdb"),
    out_dir: Path = Path("results/bills/cli_run"),
) -> dict[str, object]:
    """Parse a local or remote legislative bill HTML and produce full CI reports."""
    if (html_path is None) == (url is None):
        raise ValueError("Provide exactly one of html_path or url")

    if url is not None:
        download_dir.mkdir(parents=True, exist_ok=True)
        fname = Path(url.split("?")[0]).name or "bill.html"
        target_html = download_dir / fname
        with urllib.request.urlopen(url, timeout=30) as resp:  # noqa: S310
            target_html.write_bytes(resp.read())
        source_url = url
    else:
        assert html_path is not None
        target_html = html_path
        source_url = f"file://{target_html.resolve()}"

    html_sha = _sha256_bytes(target_html.read_bytes())
    resolved_bill_id = bill_id or target_html.stem.upper()

    by_article = extract_dispositif_articles(target_html)
    if not by_article:
        raise ValueError(f"No legislative dispositif articles extracted from {target_html}")

    if all_articles or not articles:
        selected = list(by_article.keys())
    else:
        selected = articles

    out_dir.mkdir(parents=True, exist_ok=True)
    write_slice_text(by_article, selected, out_dir / "bill_slice.txt")

    patch = parse_bill_slice(
        by_article,
        selected,
        bill_id=resolved_bill_id,
        source_url=source_url,
        html_sha256=html_sha,
    )
    (out_dir / "parsed_patch.json").write_text(patch.model_dump_json(indent=2), encoding="utf-8")

    report = run_patch_ci(patch, duckdb_path)
    (out_dir / "lint_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (out_dir / "lint_summary.md").write_text(render_summary_markdown(report), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Generic French legislative bill CI CLI")
    parser.add_argument("--html", type=Path, default=None, help="Path to local bill HTML")
    parser.add_argument("--url", type=str, default=None, help="Sénat/Assemblée nationale bill HTML URL")
    parser.add_argument("--download-dir", type=Path, default=Path("bills/raw"))
    parser.add_argument("--bill-id", type=str, default=None)
    parser.add_argument("--articles", nargs="*", default=None, help="Specific bill articles (e.g. 'Article 10')")
    parser.add_argument("--all-articles", action="store_true", help="Parse all articles present in the bill")
    parser.add_argument("--duckdb", type=Path, default=Path("data/snapshot.duckdb"))
    parser.add_argument("--out-dir", type=Path, default=Path("results/bills/cli_run"))
    args = parser.parse_args()

    report = run_bill_ci_cli(
        html_path=args.html,
        url=args.url,
        download_dir=args.download_dir,
        bill_id=args.bill_id,
        articles=args.articles,
        all_articles=args.all_articles,
        duckdb_path=args.duckdb,
        out_dir=args.out_dir,
    )
    print(f"Wrote CI artifacts to {args.out_dir}")
    print(
        f"Articles={len(report['selected_bill_articles'])}, "
        f"Ops={report['patch_summary']['total_operations']} "
        f"(whole={report['patch_summary']['parsed_whole_article_operations']}), "
        f"Soufflé={report['souffle_ci_runtime_sec']}s, "
        f"L3_impacted={report['l3_repeal_impact_77_texts']['total_impacted_articles']}"
    )


if __name__ == "__main__":
    main()
