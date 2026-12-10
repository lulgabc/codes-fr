"""Local HTTP server for the Codes-FR dashboard and live 3-engine legal evaluators."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from functools import partial
import html
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from typing import Any
from urllib.parse import parse_qs, urlparse


ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from dashboard import corpus_api  # noqa: E402
STATIC_DIR = Path(__file__).resolve().parent / "static"
LINKER_DATA_DIR = ROOT_DIR / "fr-law-linker" / "data"
DUCKDB_PATH = LINKER_DATA_DIR / "snapshot.duckdb"
SQLITE_PATH = LINKER_DATA_DIR / "legi_raw.sqlite"
SEMANTICS_DIR = ROOT_DIR / "fr-law-semantics"

VALID_CONTRACTS = {"CDI", "CDD"}
VALID_FAULTS = {"NONE", "FAUTE_SIMPLE", "FAUTE_GRAVE", "FAUTE_LOURDE"}
_LEGIARTI_RE = re.compile(r"^LEGIARTI\d{12}$")
_BLOCK_BREAK_RE = re.compile(r"</?(?:p|br|div|li|tr)\b[^>]*>", re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")


def _clean_legi_xml(raw_xml: str | None) -> str:
    if not raw_xml:
        return ""
    text = _BLOCK_BREAK_RE.sub("\n", raw_xml)
    text = _TAG_RE.sub("", text)
    text = html.unescape(text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    return "\n\n".join(ln for ln in lines if ln)


def lookup_article(legi_id: str) -> dict[str, Any] | None:
    """Resolve full French statutory article text strictly read-only from local corpus DBs or bundled JSON."""
    if not _LEGIARTI_RE.fullmatch(legi_id):
        raise ValueError(f"Invalid LEGIARTI identifier: {legi_id!r}")

    legifrance_url = f"https://www.legifrance.gouv.fr/codes/article_lc/{legi_id}"

    # 1. T0 consolidated snapshot (256/258 dashboard-linked articles)
    if DUCKDB_PATH.exists():
        try:
            import duckdb

            conn = duckdb.connect(str(DUCKDB_PATH), read_only=True)
            try:
                row = conn.execute(
                    """
                    SELECT a.legi_id, COALESCE(c.titre, a.code_cid), a.raw_num, a.etat,
                           a.date_debut, a.date_fin, a.contenu_text
                    FROM articles a
                    LEFT JOIN codes c ON a.code_cid = c.code_cid
                    WHERE a.legi_id = ?
                    LIMIT 1
                    """,
                    [legi_id],
                ).fetchone()
            finally:
                conn.close()
            if row:
                return {
                    "legi_id": row[0],
                    "code_titre": row[1] or "",
                    "raw_num": row[2] or "",
                    "etat": row[3] or "",
                    "date_debut": row[4] or "",
                    "date_fin": row[5] or "",
                    "contenu_text": (row[6] or "").strip(),
                    "source": "snapshot.duckdb",
                    "legifrance_url": legifrance_url,
                }
        except ImportError:
            pass

    # 2. Raw DILA LEGI SQLite archive (recovers historical 2008 articles such as L.1234-9/R.1234-2 pre-2017)
    if SQLITE_PATH.exists():
        sconn = sqlite3.connect(f"file:{SQLITE_PATH}?mode=ro", uri=True)
        try:
            row = sconn.execute(
                """
                SELECT id, num, etat, date_debut, date_fin, bloc_textuel, dossier
                FROM articles
                WHERE id = ?
                LIMIT 1
                """,
                (legi_id,),
            ).fetchone()
        finally:
            sconn.close()
        if row:
            return {
                "legi_id": row[0],
                "code_titre": row[6] or "Code du travail",
                "raw_num": row[1] or "",
                "etat": row[2] or "",
                "date_debut": row[3] or "",
                "date_fin": row[4] or "",
                "contenu_text": _clean_legi_xml(row[5]),
                "source": "legi_raw.sqlite",
                "legifrance_url": legifrance_url,
            }

    # 3. Bundled fallback from data.json (for minimal CI runners without heavy DBs)
    data_path = STATIC_DIR / "data.json"
    if data_path.exists():
        data = json.loads(data_path.read_text(encoding="utf-8"))
        wb = data.get("workspace_b", {})
        for art in [
            *wb.get("slice1_articles", []),
            *wb.get("slice2_articles", []),
            *corpus_api.FALLBACK_CONST_ANCHORS,
        ]:
            if art.get("legi_id") == legi_id:
                return {
                    "legi_id": legi_id,
                    "code_titre": art.get("code_titre", "Code du travail"),
                    "raw_num": art.get("raw_num", ""),
                    "etat": art.get("etat", "VIGUEUR"),
                    "date_debut": art.get("date_debut", ""),
                    "date_fin": "2999-01-01",
                    "contenu_text": art.get("excerpt") or art.get("contenu_text", ""),
                    "source": "data.json",
                    "legifrance_url": legifrance_url,
                }
    return None


def _build_exec_env() -> dict[str, str]:
    env = os.environ.copy()
    extra_paths = [
        str(Path.home() / ".elan" / "bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
    ]
    current_path = env.get("PATH", "")
    parts = [p for p in extra_paths if Path(p).exists()]
    if current_path:
        parts.append(current_path)
    env["PATH"] = ":".join(parts)
    return env


def _round_half_up(q: Fraction) -> int:
    if q <= 0:
        return 0
    return (2 * q.numerator + q.denominator) // (2 * q.denominator)


def _compute_pre2017_severance(vec: dict[str, Any]) -> dict[str, Any]:
    """Exact rational evaluation of pre-September 2017 statutory rules (L.1234-9 >= 12m, R.1234-2 1/5 + 2/15)."""
    eligible = (
        vec["contract_type"] == "CDI"
        and vec["fault_level"] in ("NONE", "FAUTE_SIMPLE")
        and vec["eligibility_months"] >= 12
    )
    if not eligible:
        return {"status": "ineligible", "cents_half_up": 0, "exact_num": 0, "exact_den": 1}

    n = max(1, min(12, vec["service_months_count"]))
    avg_n = Fraction(vec["last_n_months_total_cents"], n)
    prorata_bonus = Fraction(vec["last_3m_annual_bonus_cents"] * 3, 12)
    avg_3 = Fraction(vec["last_3m_regular_cents"] + prorata_bonus, 3)
    ref_sal = max(avg_n, avg_3)

    m = vec["calculation_months"]
    factor = Fraction(m, 60) + Fraction(max(0, m - 120), 90)
    amount = ref_sal * factor
    return {
        "status": "eligible",
        "cents_half_up": _round_half_up(amount),
        "exact_num": amount.numerator,
        "exact_den": amount.denominator,
    }


def _validate_nonneg_int(payload: dict[str, Any], key: str, lo: int = 0, hi: int = 1_000_000_000) -> int:
    if key not in payload:
        raise ValueError(f"Missing required field '{key}'")
    raw = payload[key]
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError(f"Field '{key}' must be a number")
    if isinstance(raw, float) and not raw.is_integer():
        raise ValueError(f"Field '{key}' must be an integer")
    val = int(raw)
    if val < lo or val > hi:
        raise ValueError(f"Field '{key}'={val} out of range [{lo}, {hi}]")
    return val


def validate_case_payload(payload: dict[str, Any], include_abusive: bool = False) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("JSON object body expected")

    contract = payload.get("contract_type")
    if contract not in VALID_CONTRACTS:
        raise ValueError(f"contract_type must be one of {sorted(VALID_CONTRACTS)}")

    fault = payload.get("fault_level")
    if fault not in VALID_FAULTS:
        raise ValueError(f"fault_level must be one of {sorted(VALID_FAULTS)}")

    elig = _validate_nonneg_int(payload, "eligibility_months", 0, 720)
    calc = _validate_nonneg_int(payload, "calculation_months", 0, 720)
    svc = _validate_nonneg_int(payload, "service_months_count", 1, 12)
    last_n = _validate_nonneg_int(payload, "last_n_months_total_cents", 0, 500_000_000)
    reg_3 = _validate_nonneg_int(payload, "last_3m_regular_cents", 0, 500_000_000)
    bonus_3 = _validate_nonneg_int(payload, "last_3m_annual_bonus_cents", 0, 500_000_000)

    out: dict[str, Any] = {
        "contract_type": contract,
        "fault_level": fault,
        "eligibility_months": elig,
        "calculation_months": calc,
        "service_months_count": svc,
        "last_n_months_total_cents": last_n,
        "last_3m_regular_cents": reg_3,
        "last_3m_annual_bonus_cents": bonus_3,
    }
    if include_abusive:
        abusive = payload.get("abusive_refusal", False)
        if not isinstance(abusive, bool):
            raise ValueError("abusive_refusal must be a boolean")
        out["abusive_refusal"] = abusive
    return out


def _run_one_engine(cmd: list[str], line_json: str, env: dict[str, str]) -> dict[str, Any]:
    proc = subprocess.run(
        cmd,
        cwd=str(SEMANTICS_DIR),
        env=env,
        input=line_json + "\n",
        text=True,
        capture_output=True,
        check=True,
        timeout=15,
    )
    first_line = proc.stdout.strip().splitlines()[-1]
    return json.loads(first_line)


def evaluate_three_way_severance(vec: dict[str, Any]) -> dict[str, Any]:
    t0 = time.perf_counter()
    env = _build_exec_env()
    line = json.dumps(vec)
    cmds = {
        "prolog": ["swipl", "-p", "library=prolog", "-q", "prolog/eval_cli.pl"],
        "lean": ["lean/.lake/build/bin/severance-eval"],
        "publicodes": ["node", "diff/oracle_publicodes.mjs"],
    }
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {k: pool.submit(_run_one_engine, cmd, line, env) for k, cmd in cmds.items()}
        results = {k: fut.result() for k, fut in futures.items()}

    p = results["prolog"]
    l = results["lean"]
    o = results["publicodes"]

    exact_match = p == l
    oracle_diff_cents = int(o["cents_float_round"]) - int(l["cents_half_up"])
    rounding_artifact = (
        exact_match
        and l["status"] == o["status"]
        and l["status"] == "eligible"
        and oracle_diff_cents != 0
        and l["exact_den"] == 2
        and (l["exact_num"] % 2 == 1)
    )

    pre2017 = _compute_pre2017_severance(vec)
    macron_gain_cents = int(l["cents_half_up"]) - int(pre2017["cents_half_up"])

    return {
        "input": vec,
        "prolog": p,
        "lean": l,
        "publicodes": o,
        "engines_exact_match": exact_match,
        "oracle_diff_cents": oracle_diff_cents,
        "ieee754_midpoint_detected": rounding_artifact,
        "pre_2017": pre2017,
        "macron_gain_cents": macron_gain_cents,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
    }


def evaluate_three_way_inaptitude(vec: dict[str, Any]) -> dict[str, Any]:
    t0 = time.perf_counter()
    env = _build_exec_env()
    line = json.dumps(vec)
    cmds = {
        "prolog": ["swipl", "-p", "library=prolog", "-q", "prolog/eval_inaptitude_cli.pl"],
        "lean": ["lean/.lake/build/bin/inaptitude-eval"],
        "publicodes": ["node", "diff/oracle_inaptitude.mjs"],
    }
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {k: pool.submit(_run_one_engine, cmd, line, env) for k, cmd in cmds.items()}
        results = {k: fut.result() for k, fut in futures.items()}

    p = results["prolog"]
    l = results["lean"]
    o = results["publicodes"]

    exact_match = p == l
    oracle_diff_cents = int(o["cents_float_round"]) - int(l["cents_half_up"])

    base_f = Fraction(int(l["exact_num"]), 2 * int(l["exact_den"]))
    base_pre_round = _round_half_up(base_f)
    base_is_half = base_f.denominator == 2 and (base_f.numerator % 2 == 1)
    in_scope = o.get("oracle_scope") == "IN_SCOPE"

    pre_rounding_detected = bool(
        in_scope
        and l["status"] == "eligible"
        and o["status"] == "eligible"
        and oracle_diff_cents != 0
        and (
            int(o["cents_float_round"]) == 2 * base_pre_round
            or (base_is_half and int(o["cents_float_round"]) == 2 * (base_pre_round - 1))
        )
    )

    return {
        "input": vec,
        "prolog": p,
        "lean": l,
        "publicodes": o,
        "engines_exact_match": exact_match,
        "oracle_diff_cents": oracle_diff_cents,
        "pre_rounding_artifact_detected": pre_rounding_detected,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
    }


def check_engines_available() -> dict[str, bool]:
    env = _build_exec_env()
    path = env["PATH"]
    lean_bin = SEMANTICS_DIR / "lean" / ".lake" / "build" / "bin"
    return {
        "prolog": shutil.which("swipl", path=path) is not None,
        "lean": (lean_bin / "severance-eval").exists() and (lean_bin / "inaptitude-eval").exists(),
        "publicodes": shutil.which("node", path=path) is not None and (SEMANTICS_DIR / "node_modules").exists(),
    }


class _DashboardHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


class DashboardHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_json(self, status: HTTPStatus, body: dict[str, Any]) -> None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0 or length > 65536:
            raise ValueError("Invalid request body length")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "engines": check_engines_available(),
                    "data_mode": corpus_api.data_mode(),
                },
            )
            return
        if path == "/api/codes":
            try:
                out = corpus_api.list_codes(
                    query=qs.get("q", [""])[0],
                    sort_by=qs.get("sort_by", ["internal_dangling"])[0],
                    limit=int(qs.get("limit", ["77"])[0]),
                )
                self._send_json(HTTPStatus.OK, out)
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        if path == "/api/search":
            try:
                out = corpus_api.search_articles(
                    query=qs.get("q", [""])[0],
                    code_cid=qs.get("code", [""])[0],
                    limit=int(qs.get("limit", ["20"])[0]),
                )
                self._send_json(HTTPStatus.OK, out)
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        if path == "/api/taxonomy":
            try:
                out = corpus_api.get_fault_taxonomy(family=qs.get("family", [""])[0])
                self._send_json(HTTPStatus.OK, out)
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        if path == "/api/theorems":
            out = corpus_api.list_theorems(
                workspace=qs.get("workspace", [""])[0],
                query=qs.get("q", [""])[0],
            )
            self._send_json(HTTPStatus.OK, out)
            return
        if path.startswith("/api/article/"):
            legi_id = path.removeprefix("/api/article/").strip("/")
            try:
                article = lookup_article(legi_id)
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return
            if article is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Article not found locally: {legi_id}"})
                return
            self._send_json(HTTPStatus.OK, article)
            return
        if path == "/" or path == "":
            self.path = "/index.html"
        else:
            self.path = path
        super().do_GET()

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path not in ("/api/eval-severance", "/api/eval-inaptitude", "/api/lint-bill"):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
            return
        try:
            payload = self._read_json_body()
            if path == "/api/lint-bill":
                out = corpus_api.lint_bill_abrogations(
                    abrogate_ids=payload.get("abrogate_ids", []),
                    label=str(payload.get("label", "")),
                )
                self._send_json(HTTPStatus.OK, out)
                return
            if path == "/api/eval-severance":
                vec = validate_case_payload(payload, include_abusive=False)
                out = evaluate_three_way_severance(vec)
            else:
                vec = validate_case_payload(payload, include_abusive=True)
                out = evaluate_three_way_inaptitude(vec)
            self._send_json(HTTPStatus.OK, out)
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except subprocess.SubprocessError as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Engine invocation failed: {exc}"})


def create_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    handler = partial(DashboardHandler, directory=str(STATIC_DIR))
    return _DashboardHTTPServer((host, port), handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the Codes-FR Audit & Verification Dashboard.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    if not (STATIC_DIR / "data.json").exists():
        raise SystemExit(f"Missing {STATIC_DIR / 'data.json'}; run dashboard/build_data.py first.")

    server = create_server(args.host, args.port)
    print(f"Codes-FR Dashboard listening at http://{args.host}:{args.port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down dashboard server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
