"""Protocol & tool tests for the Codes-FR stdio MCP server (local DuckDB + CI fallback)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

from dashboard import corpus_api
import mcp_server

ROOT = Path(__file__).resolve().parent.parent


def _rpc_session(requests: list[dict]) -> list[dict]:
    stdin_payload = "\n".join(json.dumps(r) for r in requests) + "\n"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "mcp_server.py")],
        cwd=str(ROOT),
        input=stdin_payload,
        text=True,
        capture_output=True,
        timeout=30,
        check=True,
    )
    return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]


def test_mcp_stdio_protocol_and_tools() -> None:
    reqs = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "pytest"}},
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 4, "method": "resources/list"},
        {"jsonrpc": "2.0", "id": 5, "method": "resources/read", "params": {"uri": "codes-fr://taxonomy"}},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "list_codes", "arguments": {"query": "travail", "limit": 5}}},
        {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "search_articles", "arguments": {"query": "L1234-9", "limit": 5}}},
        {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "get_article", "arguments": {"legi_id": "LEGIARTI000035644154"}}},
        {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "get_article_citations", "arguments": {"legi_id": "LEGIARTI000035644154"}}},
        {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "get_fault_taxonomy", "arguments": {"family": "reference"}}},
        {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "list_theorems", "arguments": {"workspace": "fr-law-corpus"}}},
        {
            "jsonrpc": "2.0",
            "id": 12,
            "method": "tools/call",
            "params": {
                "name": "lint_bill_abrogations",
                "arguments": {"abrogate_ids": ["LEGIARTI000035644154", "LEGIARTI000019240655"]},
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 13,
            "method": "tools/call",
            "params": {"name": "get_article", "arguments": {"legi_id": "BAD_ID"}},
        },
    ]
    resps = {r["id"]: r for r in _rpc_session(reqs)}

    assert resps[1]["result"]["serverInfo"]["name"] == "codes-fr"
    assert resps[1]["result"]["protocolVersion"] == "2025-11-25"
    assert resps[2]["result"] == {}

    tool_names = {t["name"] for t in resps[3]["result"]["tools"]}
    assert tool_names == {
        "list_codes",
        "search_articles",
        "get_article",
        "get_article_citations",
        "get_fault_taxonomy",
        "list_theorems",
        "lint_bill_abrogations",
        "eval_labor_law",
    }

    res_uris = {r["uri"] for r in resps[4]["result"]["resources"]}
    assert res_uris == {"codes-fr://taxonomy", "codes-fr://theorems"}
    tax_res = json.loads(resps[5]["result"]["contents"][0]["text"])
    assert tax_res["grand_total"] == 52567

    codes = json.loads(resps[6]["result"]["content"][0]["text"])
    assert codes["total_matching"] >= 1
    assert any(c["code_cid"] == "LEGITEXT000006072050" for c in codes["codes"])

    search = json.loads(resps[7]["result"]["content"][0]["text"])
    assert search["count"] >= 1
    assert any(r["legi_id"] == "LEGIARTI000035644154" for r in search["results"])

    art = json.loads(resps[8]["result"]["content"][0]["text"])
    assert art["legi_id"] == "LEGIARTI000035644154"
    assert art["_meta_scope"]["not_legal_advice"] is True

    cites = json.loads(resps[9]["result"]["content"][0]["text"])
    assert cites["incoming_count"] >= 1

    tax = json.loads(resps[10]["result"]["content"][0]["text"])
    assert tax["family_totals"]["reference"] == 46330
    assert all(e["family"] == "reference" for e in tax["entries"])

    thms = json.loads(resps[11]["result"]["content"][0]["text"])
    assert thms["summary"]["mutation_audit"]["survivors"] == 0
    assert thms["count"] >= 15

    lint = json.loads(resps[12]["result"]["content"][0]["text"])
    assert lint["broken_incoming_total"] >= 1
    assert len(lint["entrenchment_warnings"]) == 1
    assert lint["entrenchment_warnings"][0]["legi_id"] == "LEGIARTI000019240655"

    assert resps[13]["result"]["isError"] is True


def test_mcp_ci_fallback_without_duckdb(monkeypatch) -> None:
    monkeypatch.setattr(corpus_api, "DUCKDB_PATH", ROOT / "nonexistent.duckdb")
    monkeypatch.setattr(corpus_api, "SQLITE_PATH", ROOT / "nonexistent.sqlite")

    assert corpus_api.data_mode() == "fallback_json"
    sr = corpus_api.search_articles("L1234-9")
    assert sr["count"] >= 1
    assert sr["_meta_scope"]["data_mode"] == "fallback_json"

    lint = corpus_api.lint_bill_abrogations(["LEGIARTI000006527528", "LEGIARTI000019240655"])
    assert lint["broken_incoming_total"] == 3
    assert len(lint["entrenchment_warnings"]) == 1

    cites = corpus_api.get_article_citations("LEGIARTI000035644154")
    assert cites["incoming_count"] >= 1

    bad_resp = mcp_server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {"name": "search_articles", "arguments": {"query": "   "}},
        }
    )
    assert bad_resp is not None
    assert bad_resp["result"]["isError"] is True
