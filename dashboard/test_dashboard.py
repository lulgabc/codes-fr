"""End-to-end automated tests for the Codes-FR dashboard data, offline article inspector, & 3-engine API."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import pytest

from pathlib import Path

from dashboard import corpus_api, server as dash_server
from dashboard.server import SQLITE_PATH, STATIC_DIR, create_server


@pytest.fixture(scope="module")
def live_server():
    server = create_server("127.0.0.1", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


def _http_open(req: urllib.request.Request | str, timeout: int = 20):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return opener.open(req, timeout=timeout)


def _http_json(url: str, payload: dict | None = None) -> tuple[int, dict]:
    if payload is None:
        req = urllib.request.Request(url, method="GET")
    else:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
    try:
        with _http_open(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def test_prebuilt_data_snapshot_integrity() -> None:
    data_path = STATIC_DIR / "data.json"
    assert data_path.exists()
    assert data_path.stat().st_size < 1_000_000

    d = json.loads(data_path.read_text(encoding="utf-8"))
    wa = d["workspace_a"]
    wb = d["workspace_b"]

    assert wa["corpus"]["texts_count"] == 77
    assert wa["corpus"]["active_articles"] == 165470
    assert len(wa["datalog"]["codes"]) == 77
    assert len(wa["datalog"]["sccs"]) == 75
    assert wa["datalog"]["run_meta"]["counts"]["internal_dangling"] == 45013
    assert wa["heuristics"]["epistemic_tier"] == "AUTOMATED_SILVER"
    assert wa["heuristics"]["human_expert_verified"] is False
    assert wa["bills"]["full52"]["patch_summary"]["total_operations"] == 426
    assert len(wb["theorems"]) == 14
    assert all(t["axioms"] == "[propext, Quot.sound]" for t in wb["theorems"])
    atlas = d["atlas_3d"]
    assert len(atlas["galaxy"]["nodes"]) == 77
    assert len(atlas["galaxy"]["edges"]) >= 100
    assert len(atlas["witnesses"]) >= 6


def test_static_pages_and_health(live_server: str) -> None:
    with _http_open(f"{live_server}/?test=1", timeout=5) as resp:
        assert resp.status == 200
        html = resp.read().decode("utf-8")
        assert 'role="tablist"' in html
        assert 'id="tab-atlas"' in html
        assert 'id="article-dialog"' in html
        assert "Codes-FR" in html

    for rel_asset in ("atlas3d.js", "vendor/three.bundle.min.js", "vendor/THREE-LICENSE.txt"):
        with _http_open(f"{live_server}/{rel_asset}", timeout=5) as resp:
            assert resp.status == 200
            assert len(resp.read()) > 100

    status, health = _http_json(f"{live_server}/api/health?v=1")
    assert status == 200
    assert health["status"] == "ok"
    assert health["engines"] == {"prolog": True, "lean": True, "publicodes": True}


def test_article_lookup_endpoints(live_server: str) -> None:
    # Active article (served from snapshot.duckdb locally or data.json fallback in CI)
    status, art = _http_json(f"{live_server}/api/article/LEGIARTI000035644154")
    assert status == 200
    assert art["legi_id"] == "LEGIARTI000035644154"
    assert "contrat de travail à durée indéterminée" in art["contenu_text"].lower()

    # Historical 2008 article recovered from raw SQLite when DB exists locally
    if SQLITE_PATH.exists():
        status_hist, art_hist = _http_json(f"{live_server}/api/article/LEGIARTI000019071120")
        assert status_hist == 200
        assert art_hist["source"] == "legi_raw.sqlite"
        assert "année d'ancienneté" in art_hist["contenu_text"].lower()

    status_bad, err_bad = _http_json(f"{live_server}/api/article/BAD_ID")
    assert status_bad == 400
    assert "error" in err_bad


def test_live_severance_api_ieee754_witness(live_server: str) -> None:
    payload = {
        "contract_type": "CDI",
        "fault_level": "NONE",
        "eligibility_months": 10,
        "calculation_months": 16,
        "service_months_count": 10,
        "last_n_months_total_cents": 4597308,
        "last_3m_regular_cents": 2298654,
        "last_3m_annual_bonus_cents": 2298654,
    }
    status, res = _http_json(f"{live_server}/api/eval-severance", payload)
    assert status == 200
    assert res["engines_exact_match"] is True
    assert res["prolog"] == res["lean"]
    assert res["lean"]["cents_half_up"] == 319258
    assert res["publicodes"]["cents_float_round"] == 319257
    assert res["oracle_diff_cents"] == -1
    assert res["ieee754_midpoint_detected"] is True


def test_live_inaptitude_api_prerounding_witness(live_server: str) -> None:
    payload = {
        "contract_type": "CDI",
        "fault_level": "NONE",
        "abusive_refusal": False,
        "eligibility_months": 121,
        "calculation_months": 121,
        "service_months_count": 12,
        "last_n_months_total_cents": 3600000,
        "last_3m_regular_cents": 900000,
        "last_3m_annual_bonus_cents": 0,
    }
    status, res = _http_json(f"{live_server}/api/eval-inaptitude", payload)
    assert status == 200
    assert res["engines_exact_match"] is True
    assert res["prolog"] == res["lean"]
    assert res["lean"]["cents_half_up"] == 1516667
    assert res["lean"]["notice_months"] == 2
    assert res["publicodes"]["cents_float_round"] == 1516666
    assert res["pre_rounding_artifact_detected"] is True


def test_invalid_payload_returns_400(live_server: str) -> None:
    status, err = _http_json(
        f"{live_server}/api/eval-severance",
        {
            "contract_type": "INVALID",
            "fault_level": "NONE",
            "eligibility_months": 10,
            "calculation_months": 10,
            "service_months_count": 10,
            "last_n_months_total_cents": 1000,
            "last_3m_regular_cents": 1000,
            "last_3m_annual_bonus_cents": 0,
        },
    )
    assert status == 400
    assert "error" in err


def test_aligned_corpus_rest_endpoints(live_server: str) -> None:
    status_codes, codes = _http_json(f"{live_server}/api/codes?q=travail&limit=5")
    assert status_codes == 200
    assert codes["total_matching"] >= 1
    assert any(c["code_cid"] == "LEGITEXT000006072050" for c in codes["codes"])

    status_search, search = _http_json(f"{live_server}/api/search?q=L1234-9&limit=5")
    assert status_search == 200
    assert search["count"] >= 1
    assert any(r["legi_id"] == "LEGIARTI000035644154" for r in search["results"])

    status_bad_search, err_search = _http_json(f"{live_server}/api/search?q=")
    assert status_bad_search == 400
    assert "error" in err_search

    status_tax, tax = _http_json(f"{live_server}/api/taxonomy")
    assert status_tax == 200
    assert tax["grand_total"] == 52567
    assert set(tax["family_totals"]) == {"reference", "numbering", "wording", "logic", "outdated"}

    status_thm, thm = _http_json(f"{live_server}/api/theorems?workspace=fr-law-corpus")
    assert status_thm == 200
    assert thm["summary"]["mutation_audit"]["survivors"] == 0
    assert thm["count"] >= 15

    status_lint, lint = _http_json(
        f"{live_server}/api/lint-bill",
        {"abrogate_ids": ["LEGIARTI000035644154", "LEGIARTI000019240655"], "label": "Pytest Bill"},
    )
    assert status_lint == 200
    assert lint["broken_incoming_total"] >= 1
    assert any(w["legi_id"] == "LEGIARTI000019240655" for w in lint["entrenchment_warnings"])

    status_bad_lint, err_lint = _http_json(
        f"{live_server}/api/lint-bill",
        {"abrogate_ids": ["INVALID_ID"]},
    )
    assert status_bad_lint == 400
    assert "error" in err_lint


def test_ci_fallback_rest_endpoints(live_server: str, monkeypatch: pytest.MonkeyPatch) -> None:
    missing = Path("/tmp/nonexistent-codes-fr-db")
    monkeypatch.setattr(corpus_api, "DUCKDB_PATH", missing)
    monkeypatch.setattr(corpus_api, "SQLITE_PATH", missing)
    monkeypatch.setattr(dash_server, "DUCKDB_PATH", missing)
    monkeypatch.setattr(dash_server, "SQLITE_PATH", missing)

    status_h, health = _http_json(f"{live_server}/api/health")
    assert status_h == 200
    assert health["data_mode"] == "fallback_json"

    status_s, sr = _http_json(f"{live_server}/api/search?q=L1234-9")
    assert status_s == 200
    assert sr["count"] >= 1
    assert sr["_meta_scope"]["data_mode"] == "fallback_json"

    status_c, const = _http_json(f"{live_server}/api/article/LEGIARTI000019240655")
    assert status_c == 200
    assert const["source"] == "data.json"
    assert "révision" in const["contenu_text"].lower()

    status_l, lint = _http_json(
        f"{live_server}/api/lint-bill",
        {"abrogate_ids": ["LEGIARTI000006527528", "LEGIARTI000019240655"]},
    )
    assert status_l == 200
    assert lint["broken_incoming_total"] == 3
    assert len(lint["entrenchment_warnings"]) == 1


def test_build_standalone_github_pages(tmp_path: Path) -> None:
    from scripts.build_pages import build_pages

    root = Path(__file__).resolve().parent.parent
    summary = build_pages(root, tmp_path / "site")
    assert summary["galaxy_nodes"] == 77
    assert summary["galaxy_edges"] >= 100
    assert (tmp_path / "site" / ".nojekyll").exists()
    assert (tmp_path / "site" / "3d.html").exists()
    assert (tmp_path / "site" / "vendor" / "three.bundle.min.js").exists()
