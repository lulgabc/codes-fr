"""End-to-end automated tests for the Codes-FR dashboard data, offline article inspector, & 3-engine API."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import pytest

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


def test_static_pages_and_health(live_server: str) -> None:
    with _http_open(f"{live_server}/?test=1", timeout=5) as resp:
        assert resp.status == 200
        html = resp.read().decode("utf-8")
        assert 'role="tablist"' in html
        assert 'id="article-dialog"' in html
        assert "Codes-FR" in html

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
