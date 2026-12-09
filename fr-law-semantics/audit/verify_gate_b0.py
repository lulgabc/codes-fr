"""Exit Gate B0 verifier for slice_mapping.json offsets and HUMAN_CHECKPOINT_2 lock."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import duckdb


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


def verify_offsets(
    mapping_path: Path = Path("audit/slice_mapping.json"),
    duckdb_path: Path = Path("data/snapshot.duckdb"),
) -> str:
    assert mapping_path.exists(), f"Missing {mapping_path}"
    data = json.loads(mapping_path.read_text(encoding="utf-8"))

    conn = duckdb.connect(str(duckdb_path), read_only=True)
    db_texts: dict[str, str] = {}
    for art in data["articles"]:
        lid = art["legi_id"]
        row = conn.execute(
            "SELECT contenu_text, etat FROM articles WHERE legi_id = ?", [lid]
        ).fetchone()
        assert row is not None, f"Article {lid} not found in snapshot.duckdb"
        assert row[1] == "VIGUEUR", f"Article {lid} etat={row[1]} != VIGUEUR"
        assert row[0] == art["contenu_text"], f"contenu_text mismatch for {lid}"
        db_texts[lid] = row[0]
    conn.close()

    rules = data.get("rules", [])
    assert len(rules) >= 9, f"Expected >= 9 mapped rules, got {len(rules)}"
    for rule in rules:
        lid = rule["legi_id"]
        start = rule["char_start"]
        end = rule["char_end"]
        quoted = rule["quoted_text"]
        text = db_texts[lid]
        actual = text[start:end]
        assert actual == quoted, (
            f"Offset mismatch on rule {rule['rule_id']} ({lid}[{start}:{end}]): "
            f"expected {quoted!r}, got {actual!r}"
        )

    return _sha256_file(mapping_path)


def verify_gate_b0(
    mapping_path: Path = Path("audit/slice_mapping.json"),
    duckdb_path: Path = Path("data/snapshot.duckdb"),
    approval_path: Path = Path("audit/approvals/HUMAN_CHECKPOINT_2.json"),
    check_offsets_only: bool = False,
) -> int:
    mapping_sha = verify_offsets(mapping_path, duckdb_path)
    print(f"slice_mapping.json offsets verified 100% (sha256={mapping_sha})")
    if check_offsets_only:
        return 0

    if not approval_path.exists():
        print(f"WAITING_FOR_HUMAN_CHECKPOINT_2: {approval_path} does not exist yet.")
        print(f"Review {mapping_path} (sha256={mapping_sha}) and create signed approval file.")
        return 2

    approval = json.loads(approval_path.read_text(encoding="utf-8"))
    if approval.get("checkpoint_id") != "HUMAN_CHECKPOINT_2":
        print("GATE B0 FAILED: invalid checkpoint_id", file=sys.stderr)
        return 1
    if approval.get("status") != "APPROVED":
        print(f"GATE B0 FAILED: status={approval.get('status')!r} != 'APPROVED'", file=sys.stderr)
        return 1
    reviewer = str(approval.get("reviewer", "")).strip()
    if not reviewer or any(tok in reviewer.lower() for tok in ("agent", "claude", "gemini", "llm", "ai")):
        print(f"GATE B0 FAILED: invalid reviewer={reviewer!r}", file=sys.stderr)
        return 1
    if approval.get("artifact_sha256") != mapping_sha:
        print(
            f"GATE B0 FAILED: artifact_sha256 mismatch ({approval.get('artifact_sha256')} != {mapping_sha})",
            file=sys.stderr,
        )
        return 1

    print(f"Exit Gate B0 PASSED (reviewer={reviewer}, sha256={mapping_sha})")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Workspace B Phase B0 slice mapping and lock")
    parser.add_argument("--check-offsets-only", action="store_true")
    args = parser.parse_args()
    sys.exit(verify_gate_b0(check_offsets_only=args.check_offsets_only))


if __name__ == "__main__":
    main()
