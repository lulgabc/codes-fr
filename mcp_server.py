#!/usr/bin/env python3
"""Zero-dependency stdio MCP server for Codes-FR (T0 = 2026-11-08).

Exposes verified French codified law lookup, 5-family defect taxonomy, unified
Lean 4 proof catalog, what-if bill abrogation linting, and live 3-engine
Prolog/Lean/Publicodes statutory evaluation over newline-delimited JSON-RPC 2.0.
Read-only: never modifies databases, corpus artifacts, or workspace files.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard import corpus_api, server as dash_server  # noqa: E402

SERVER_INFO = {
    "name": "codes-fr",
    "title": "Codes-FR: Verified French Codified Law (T0 2026-11-08)",
    "version": "1.0.0",
}

SUPPORTED_PROTOCOL_VERSIONS = (
    "2025-11-25",
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "list_codes",
        "description": "List active French codified texts (76 codes + 1958 Constitution) with T0 article counts and Soufflé/Lean fault counts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional substring match on code title or CID."},
                "sort_by": {
                    "type": "string",
                    "enum": ["internal_dangling", "abrogated_targets", "external_missing", "active_articles", "def_faults", "dangling_per_1k", "titre"],
                    "default": "internal_dangling",
                },
                "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 77},
            },
        },
    },
    {
        "name": "search_articles",
        "description": "Search French statutory articles by article number (e.g. L1234-9) or text keyword across T0 active corpus (or offline fallback anchors in minimal environments).",
        "inputSchema": {
            "type": "object",
            "required": ["query"],
            "properties": {
                "query": {"type": "string", "description": "Article number or statutory text substring."},
                "code_cid": {"type": "string", "description": "Optional code identifier (e.g. LEGITEXT000006072050)."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20},
            },
        },
    },
    {
        "name": "get_article",
        "description": "Fetch full metadata and verbatim statutory text for one LEGIARTI article ID from read-only snapshot.duckdb / legi_raw.sqlite / offline fallback.",
        "inputSchema": {
            "type": "object",
            "required": ["legi_id"],
            "properties": {
                "legi_id": {"type": "string", "pattern": "^LEGIARTI\\d{12}$"},
            },
        },
    },
    {
        "name": "get_article_citations",
        "description": "Inspect incoming and outgoing XML cross-references for a LEGIARTI article ID.",
        "inputSchema": {
            "type": "object",
            "required": ["legi_id"],
            "properties": {
                "legi_id": {"type": "string", "pattern": "^LEGIARTI\\d{12}$"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 40},
            },
        },
    },
    {
        "name": "get_fault_taxonomy",
        "description": "Return the Lexifina-aligned 5-family defect taxonomy (reference, numbering, wording, logic, outdated) with explicit epistemic provenance tiers.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "family": {"type": "string", "enum": ["reference", "numbering", "wording", "logic", "outdated"]},
            },
        },
    },
    {
        "name": "list_theorems",
        "description": "Browse the unified Lean 4 proof library across Workspace B semantics (14 theorems) and FrLawCorpus structural/cite/bill/mutation theorems.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "workspace": {"type": "string", "enum": ["fr-law-semantics", "fr-law-corpus"]},
                "query": {"type": "string", "description": "Filter by theorem name, statement, or summary."},
            },
        },
    },
    {
        "name": "lint_bill_abrogations",
        "description": "Simulate abrogating a list of LEGIARTI IDs against T0 incoming citations and check 1958 Constitution Art. 1 / Art. 89 entrenchment warnings.",
        "inputSchema": {
            "type": "object",
            "required": ["abrogate_ids"],
            "properties": {
                "abrogate_ids": {
                    "type": "array",
                    "items": {"type": "string", "pattern": "^LEGIARTI\\d{12}$"},
                    "minItems": 1,
                    "maxItems": 50,
                },
                "label": {"type": "string"},
            },
        },
    },
    {
        "name": "eval_labor_law",
        "description": "Run live 3-engine differential evaluation (SWI-Prolog + Lean 4 + Publicodes) on French severance (L. 1234-9) or occupational inaptitude (L. 1226-14) cases.",
        "inputSchema": {
            "type": "object",
            "required": ["slice", "contract_type", "fault_level", "eligibility_months", "calculation_months", "service_months_count", "last_n_months_total_cents", "last_3m_regular_cents", "last_3m_annual_bonus_cents"],
            "properties": {
                "slice": {"type": "string", "enum": ["severance", "inaptitude"]},
                "contract_type": {"type": "string", "enum": ["CDI", "CDD", "INTERIM"]},
                "fault_level": {"type": "string", "enum": ["NONE", "FAUTE_SIMPLE", "FAUTE_GRAVE", "FAUTE_LOURDE"]},
                "eligibility_months": {"type": "integer", "minimum": 0},
                "calculation_months": {"type": "integer", "minimum": 0},
                "service_months_count": {"type": "integer", "minimum": 1},
                "last_n_months_total_cents": {"type": "integer", "minimum": 0},
                "last_3m_regular_cents": {"type": "integer", "minimum": 0},
                "last_3m_annual_bonus_cents": {"type": "integer", "minimum": 0},
                "abusive_refusal": {"type": "boolean", "default": False},
            },
        },
    },
]

RESOURCES: list[dict[str, str]] = [
    {
        "uri": "codes-fr://taxonomy",
        "name": "Codes-FR 5-Family Fault Taxonomy",
        "description": "Verified defect counts across reference, numbering, wording, logic, and outdated families.",
        "mimeType": "application/json",
    },
    {
        "uri": "codes-fr://theorems",
        "name": "Codes-FR Unified Lean 4 Proof Catalog",
        "description": "Zero-sorry theorem inventory spanning Workspace B semantics and 77-code FrLawCorpus.",
        "mimeType": "application/json",
    },
]


class UnknownToolError(Exception):
    """Raised when an unknown MCP tool name is requested."""


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "list_codes":
        return corpus_api.list_codes(
            query=str(args.get("query", "")),
            sort_by=str(args.get("sort_by", "internal_dangling")),
            limit=int(args.get("limit", 77)),
        )
    if name == "search_articles":
        return corpus_api.search_articles(
            query=str(args.get("query", "")),
            code_cid=str(args.get("code_cid", "")),
            limit=int(args.get("limit", 20)),
        )
    if name == "get_article":
        legi_id = str(args.get("legi_id", "")).strip()
        art = dash_server.lookup_article(legi_id)
        if art is None:
            raise ValueError(f"Article not found: {legi_id}")
        art["_meta_scope"] = corpus_api.scope_metadata()
        return art
    if name == "get_article_citations":
        return corpus_api.get_article_citations(
            legi_id=str(args.get("legi_id", "")).strip(),
            limit=int(args.get("limit", 40)),
        )
    if name == "get_fault_taxonomy":
        return corpus_api.get_fault_taxonomy(family=str(args.get("family", "")))
    if name == "list_theorems":
        return corpus_api.list_theorems(
            workspace=str(args.get("workspace", "")),
            query=str(args.get("query", "")),
        )
    if name == "lint_bill_abrogations":
        return corpus_api.lint_bill_abrogations(
            abrogate_ids=args.get("abrogate_ids", []),
            label=str(args.get("label", "")),
        )
    if name == "eval_labor_law":
        slice_kind = str(args.get("slice", "")).strip()
        if slice_kind not in ("severance", "inaptitude"):
            raise ValueError("slice must be 'severance' or 'inaptitude'")
        engines = dash_server.check_engines_available()
        if not all(engines.values()):
            raise RuntimeError(f"Live 3-engine evaluators unavailable in this environment: {engines}")
        vec = dash_server.validate_case_payload(args, include_abusive=(slice_kind == "inaptitude"))
        out = (
            dash_server.evaluate_three_way_severance(vec)
            if slice_kind == "severance"
            else dash_server.evaluate_three_way_inaptitude(vec)
        )
        out["_meta_scope"] = corpus_api.scope_metadata()
        return out
    raise UnknownToolError(f"Unknown tool: {name}")


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    """Handle one parsed JSON-RPC 2.0 request object and return a response dict or None for notifications."""
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    def ok(result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def err(code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    if method == "initialize":
        requested = str(params.get("protocolVersion", "2024-11-05"))
        negotiated = requested if requested in SUPPORTED_PROTOCOL_VERSIONS else SUPPORTED_PROTOCOL_VERSIONS[-1]
        return ok(
            {
                "protocolVersion": negotiated,
                "capabilities": {"tools": {"listChanged": False}, "resources": {}},
                "serverInfo": SERVER_INFO,
            }
        )
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        name = str(params.get("name", ""))
        args = params.get("arguments") or {}
        try:
            payload = _call_tool(name, args)
            return ok({"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}], "isError": False})
        except UnknownToolError as exc:
            return err(-32602, str(exc))
        except Exception as exc:
            return ok({"content": [{"type": "text", "text": json.dumps({"error": str(exc)})}], "isError": True})
    if method == "resources/list":
        return ok({"resources": RESOURCES})
    if method == "resources/read":
        uri = str(params.get("uri", ""))
        if uri == "codes-fr://taxonomy":
            text = json.dumps(corpus_api.get_fault_taxonomy(), ensure_ascii=False, indent=2)
        elif uri == "codes-fr://theorems":
            text = json.dumps(corpus_api.list_theorems(), ensure_ascii=False, indent=2)
        else:
            return err(-32002, f"Resource not found: {uri}")
        return ok({"contents": [{"uri": uri, "mimeType": "application/json", "text": text}]})
    if req_id is None:
        return None
    return err(-32601, f"Method not found: {method}")


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}
        else:
            resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
