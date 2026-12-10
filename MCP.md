# Codes-FR Local MCP Server (`mcp_server.py`)

`mcp_server.py` is a zero-dependency, strictly read-only **Model Context Protocol (MCP)** stdio server exposing verified French codified law (`T0 = 2026-11-08`), our 5-family defect taxonomy, the unified Lean 4 proof library, interactive bill-abrogation linting, and live 3-engine (SWI-Prolog + Lean 4 + Publicodes) French labor-law verification.

## Quick Setup

### Claude Code
```bash
claude mcp add --transport stdio codes-fr -- python3 "/path/to/codes-fr/mcp_server.py"
```

### Cursor (`~/.cursor/mcp.json` or `.cursor/mcp.json`)
```json
{
  "mcpServers": {
    "codes-fr": {
      "command": "python3",
      "args": ["/path/to/codes-fr/mcp_server.py"]
    }
  }
}
```

### VS Code (`.vscode/mcp.json`)
```json
{
  "servers": {
    "codes-fr": {
      "type": "stdio",
      "command": "python3",
      "args": ["/path/to/codes-fr/mcp_server.py"]
    }
  }
}
```

### Codex CLI / Gemini CLI
```bash
codex mcp add codes-fr -- python3 /path/to/codes-fr/mcp_server.py
```

## Available Tools (8 Read-Only Tools)

| Tool | Description |
|---|---|
| `list_codes` | List the 77 active French codified texts (`76` codes + `Constitution du 4 octobre 1958`) with T0 article & fault counts |
| `search_articles` | Search articles by article number (`L1234-9`, `34`, `89`) or text keyword (`snapshot.duckdb` locally or CI JSON fallback) |
| `get_article` | Retrieve full statutory text and Legifrance link for any `LEGIARTI\d{12}` ID |
| `get_article_citations` | Retrieve incoming and outgoing XML cross-references for a `LEGIARTI` ID |
| `get_fault_taxonomy` | Query the Lexifina-aligned 5-family fault taxonomy (`reference`, `numbering`, `wording`, `logic`, `outdated`) |
| `list_theorems` | Browse the unified Lean 4 proof library (`fr-law-semantics` + `fr-law-corpus`) and mutation audit status |
| `lint_bill_abrogations` | Simulate abrogating `LEGIARTI` articles against incoming T0 references + Constitution Art. 1 / Art. 89 entrenchment |
| `eval_labor_law` | Run live 3-engine differential evaluation (`SWI-Prolog` + `Lean 4` + `Publicodes`) on `severance` or `inaptitude` cases |

## Available Resources (2 JSON Resources)
- `codes-fr://taxonomy` — complete 5-family audited fault taxonomy JSON
- `codes-fr://theorems` — complete unified Lean 4 proof catalog JSON

## Scope & Honest Disclosure
Every tool output embeds `_meta_scope`:
- Frozen to official DILA LEGI snapshot `T0 = 2026-11-08` (`not_legal_advice: true`).
- Uses `duckdb` read-only locally when `fr-law-linker/data/snapshot.duckdb` is present (`data_mode: "duckdb"`), and automatically falls back to audited prebuilt JSON bundles when running in minimal clones without local database files (`data_mode: "fallback_json"`).
