"""Integration tests for FastAPI endpoints (/api/status, /api/samples, /api/turn, /api/document, /)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
TODAY = "2026-11-29"


def test_get_index_serves_real_app_main_screen() -> None:
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    html = res.text
    assert "ShikayatSetu" in html
    assert "Try without a microphone" in html
    assert "Delete everything" in html
    assert "Guidance, not legal advice" in html


def test_get_static_assets() -> None:
    for path in ("/style.css", "/app.js", "/voice.js"):
        res = client.get(path)
        assert res.status_code == 200


def test_get_api_status() -> None:
    res = client.get("/api/status")
    assert res.status_code == 200
    data = res.json()
    assert data["mode"] in ("local", "cloud")
    assert isinstance(data["missing_keys"], list)
    assert "version" in data


def test_get_api_samples_and_run_all_four_through_turn() -> None:
    res = client.get("/api/samples")
    assert res.status_code == 200
    samples = res.json()["samples"]
    assert len(samples) == 4

    for sample in samples:
        t_res = client.post(
            "/api/turn",
            json={
                "state": None,
                "transcript": sample["transcript"],
                "lang": sample["lang"],
                "today": TODAY,
            },
        )
        assert t_res.status_code == 200
        body = t_res.json()
        assert body["verdict"]["status"] == sample["expected_status"], (
            f"Sample {sample['id']} expected {sample['expected_status']}, got {body['verdict']['status']}"
        )


def test_multi_turn_stateless_flow_with_readback_confirmation() -> None:
    # Turn 1: User speaks incomplete consumer complaint
    r1 = client.post(
        "/api/turn",
        json={
            "state": None,
            "transcript": "Maine LG ka TV 55,000 mein kharida aur woh kharab hai",
            "lang": "hi-IN",
            "today": TODAY,
        },
    )
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["verdict"]["status"] == "NEED_INFO"
    assert b1["verdict"]["missing"] == ["event_date"]
    assert b1["state"]["awaiting"] == "event_date"
    assert b1["next_question"] is not None
    assert len(b1["next_question"].split()) <= 12

    # Turn 2: User answers the pending date question -> triggers confirm phase with readback
    r2 = client.post(
        "/api/turn",
        json={
            "state": b1["state"],
            "transcript": "pichle mahine",
            "lang": "hi-IN",
            "today": TODAY,
        },
    )
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["verdict"]["status"] == "READY"
    assert b2["verdict"]["forum"] == "District Commission"
    assert b2["phase"] == "confirm"
    assert b2["readback"] is not None
    assert "fifty-five thousand rupees" in b2["readback"]

    # Turn 3: User says "Haan" to confirm -> phase becomes "complete"
    r3 = client.post(
        "/api/turn",
        json={
            "state": b2["state"],
            "transcript": "Haan",
            "lang": "hi-IN",
            "today": TODAY,
        },
    )
    assert r3.status_code == 200
    b3 = r3.json()
    assert b3["state"]["confirmed"] is True
    assert b3["phase"] == "complete"
    assert b3["readback"] is None

    # Generate PDF document from final state
    doc_res = client.post(
        "/api/document",
        json={"state": b3["state"], "today": TODAY, "format": "pdf"},
    )
    assert doc_res.status_code == 200
    assert doc_res.headers["content-type"] == "application/pdf"
    assert doc_res.content.startswith(b"%PDF")

    # Generate HTML print view from final state
    html_res = client.post(
        "/api/document",
        json={"state": b3["state"], "today": TODAY, "format": "html"},
    )
    assert html_res.status_code == 200
    assert "text/html" in html_res.headers["content-type"]
    assert "Guidance only, not legal advice" in html_res.text
