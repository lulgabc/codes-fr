#!/usr/bin/env bash
# Zero-trust static & kernel axiom audit across both fr-law-semantics and fr-law-corpus.
# Inspired by leanvidhan/tools/audit.sh.
# Usage:
#   bash scripts/audit_all.sh       # full local audit (requires full fr-law-corpus build)
#   bash scripts/audit_all.sh --ci  # CI audit (checks full fr-law-semantics + CI-built fr-law-corpus modules)
set -euo pipefail

export PATH="$HOME/.elan/bin:$PATH"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODE="${1:-full}"

echo "=== 1. Static source ban across all Lean 4 files ==="
python3 - "$ROOT" <<'PYEOF'
import pathlib, re, sys

root = pathlib.Path(sys.argv[1])
targets = [
    root / "fr-law-semantics" / "lean" / "FrLaw.lean",
    *sorted((root / "fr-law-semantics" / "lean" / "FrLaw").rglob("*.lean")),
    root / "fr-law-corpus" / "FrLawCorpus.lean",
    *sorted((root / "fr-law-corpus" / "FrLawCorpus").rglob("*.lean")),
]

forbidden = [
    (re.compile(r"\bsorry\b"), "sorry"),
    (re.compile(r"\bsorryAx\b"), "sorryAx"),
    (re.compile(r"\bnative_decide\b"), "native_decide"),
    (re.compile(r"(?m)^\s*axiom\b"), "custom axiom"),
    (re.compile(r"@\[extern\b"), "@[extern]"),
    (re.compile(r"implemented_by\b"), "implemented_by"),
    (re.compile(r"\bunsafe\b"), "unsafe"),
]

def strip_lean_comments(src: str) -> str:
    # Remove nested /- ... -/ block comments and -- line comments so docs/comments don't false-trigger.
    out = []
    i, n, depth = 0, len(src), 0
    in_str = False
    while i < n:
        if depth == 0 and not in_str and src[i:i+2] == "/-":
            depth += 1
            i += 2
            continue
        if depth > 0:
            if src[i:i+2] == "/-":
                depth += 1
                i += 2
            elif src[i:i+2] == "-/":
                depth -= 1
                i += 2
            else:
                if src[i] == "\n":
                    out.append("\n")
                i += 1
            continue
        if not in_str and src[i:i+2] == "--":
            while i < n and src[i] != "\n":
                i += 1
            continue
        ch = src[i]
        if ch == '"' and (i == 0 or src[i-1] != '\\'):
            in_str = not in_str
        if not in_str:
            out.append(ch)
        i += 1
    return "".join(out)

hits = []
for path in targets:
    stripped = strip_lean_comments(path.read_text(encoding="utf-8"))
    for pat, label in forbidden:
        if pat.search(stripped):
            hits.append(f"{path.relative_to(root)}: forbidden token '{label}'")

if hits:
    print("\n".join(hits))
    sys.exit(1)
print(f"Static ban clean across {len(targets)} Lean files (0 sorry, 0 native_decide, 0 custom axioms).")
PYEOF

check_axiom_output() {
  local label="$1"
  local out="$2"
  echo "$out"
  if echo "$out" | grep -qE 'sorryAx|Lean\.ofReduceBool|Lean\.trustCompiler'; then
    echo "ERROR [$label]: forbidden non-kernel reduction or sorryAx detected!" >&2
    exit 1
  fi
  local extra
  extra=$(echo "$out" | tr '\n' ' ' | grep -oE '\[[^]]*\]' | tr -d '[] ' | tr ',' '\n' | sed '/^$/d' | sort -u | grep -vE '^(propext|Classical\.choice|Quot\.sound)$' || true)
  if [ -n "$extra" ]; then
    echo "ERROR [$label]: unexpected axioms: $extra" >&2
    exit 1
  fi
}

echo "=== 2. Kernel axiom check: fr-law-semantics ==="
SEM_OUT="$(cd "$ROOT/fr-law-semantics/lean" && lake env lean scripts/check_axioms.lean)"
check_axiom_output "fr-law-semantics" "$SEM_OUT"

echo "=== 3. Kernel axiom check: fr-law-corpus ($MODE) ==="
if [ "$MODE" = "--ci" ]; then
  CORP_OUT="$(cd "$ROOT/fr-law-corpus" && lake env lean scripts/check_axioms_ci.lean)"
else
  CORP_OUT="$(cd "$ROOT/fr-law-corpus" && lake env lean scripts/check_axioms.lean)"
fi
check_axiom_output "fr-law-corpus" "$CORP_OUT"

echo "AUDIT ALL PASSED (0 sorry, 0 native_decide, standard Lean axioms only)"
