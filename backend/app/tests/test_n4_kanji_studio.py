import uuid

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def _new_user() -> dict[str, str]:
    email = f"n4_{uuid.uuid4().hex[:8]}@kotoba.jp"
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SecurePassword123!", "full_name": "N4 Learner"},
    )
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_n4_textbook_extraction_inventory_and_strict_n5_isolation():
    h = _new_user()

    # Dashboard shows all 172 GENKI II N4 Kanji across 11 lessons (13-23)
    dash = client.get("/api/v1/n4-kanji/dashboard", headers=h)
    assert dash.status_code == 200
    body = dash.json()
    assert body["metrics"]["total_kanji"] == 172
    assert len(body["chapter_progress"]) == 11
    assert body["chapter_progress"][0]["lesson_number"] == 13
    assert body["chapter_progress"][-1]["lesson_number"] == 23

    # Library search & filtering
    l13 = client.get("/api/v1/n4-kanji/characters?lesson_number=13", headers=h).json()
    assert l13["total"] == 16
    mono = next(c for c in l13["characters"] if c["character"] == "物")
    assert mono["kanji_number"] == 146
    assert mono["book_page_label"] == "274"
    assert mono["has_verified_strokes"] is True

    # Full card detail includes On'yomi, Kun'yomi, textbook vocabulary, and verified KanjiVG strokes
    detail = client.get(f"/api/v1/n4-kanji/characters/{mono['id']}", headers=h).json()
    assert "ぶつ" in (detail["onyomi"] or "")
    assert "もの" in (detail["kunyomi"] or "")
    assert len(detail["vocabulary"]) >= 3
    assert detail["stroke_data"]["is_verified"] is True
    assert detail["stroke_data"]["stroke_count"] == 8
    assert len(detail["stroke_data"]["stroke_paths"]) == 8

    # Clicking "I know this" does NOT automatically mark mastered!
    act = client.post(f"/api/v1/n4-kanji/characters/{mono['id']}/action", json={"action": "self_know"}, headers=h).json()
    assert act["self_marked_known"] is True
    assert act["status"] != "mastered"

    # Strictly verify GENKI I N5 Dashboard is completely unaffected (0 N5 kanji learned)
    n5_dash = client.get("/api/v1/dashboard", headers=h).json()
    assert n5_dash["kanji_learned"] == 0


def test_n4_stroke_writing_separate_from_recognition_and_quizzes():
    h = _new_user()

    l13 = client.get("/api/v1/n4-kanji/characters?lesson_number=13", headers=h).json()["characters"]
    mono = l13[0]
    detail = client.get(f"/api/v1/n4-kanji/characters/{mono['id']}", headers=h).json()
    ref_paths = detail["stroke_data"]["stroke_paths"]

    # Simulate accurate learner strokes matching KanjiVG start/end coordinates on 260px canvas
    scale = 260.0 / 109.0
    drawn = [
        {
            "points": [
                {"x": s["start_x"] * scale, "y": s["start_y"] * scale},
                {"x": s["end_x"] * scale, "y": s["end_y"] * scale},
            ]
        }
        for s in ref_paths
    ]
    eval_res = client.post(
        "/api/v1/n4-kanji/writing/evaluate",
        json={"kanji_id": mono["id"], "strokes": drawn, "canvas_size": 260.0, "response_time_ms": 14000},
        headers=h,
    )
    assert eval_res.status_code == 200
    ev = eval_res.json()
    assert ev["passed"] is True
    assert ev["score_percent"] >= 80.0
    assert ev["writing_score"] > 0
    assert ev["recognition_score"] == 0.0  # Writing mastery strictly separate from recognition!

    # Quiz generation NEVER leaks answer before submission; server grades authoritatively
    for qtype in ("recognition", "reading", "meaning", "vocabulary", "sentence_completion", "listening", "writing"):
        qz = client.get(f"/api/v1/n4-kanji/quiz/generate?quiz_type={qtype}&lesson_number=13&count=2", headers=h)
        assert qz.status_code == 200
        qs = qz.json()["questions"]
        assert len(qs) >= 1
        assert "expected_answer" not in qs[0]

    # Submit recognition answer for 物 ("thing")
    sub = client.post(
        "/api/v1/n4-kanji/quiz/submit",
        json={
            "kanji_id": mono["id"],
            "quiz_type": "recognition",
            "prompt": "Meaning of 物",
            "submitted_answer": "thing",
            "expected_answer": "",
            "response_time_ms": 2500,
        },
        headers=h,
    )
    assert sub.status_code == 200
    assert sub.json()["is_correct"] is True

    # Smart Revision schedule & bookmarks
    revs = client.get("/api/v1/n4-kanji/revisions", headers=h).json()
    assert revs["summary"]["total_tracked"] >= 2

    bm = client.post("/api/v1/n4-kanji/bookmarks", json={"kanji_id": mono["id"], "list_name": "Lesson 13 Hard"}, headers=h)
    assert bm.status_code == 201
    bm_list = client.get("/api/v1/n4-kanji/bookmarks", headers=h).json()
    assert len(bm_list["bookmarks"]) == 1
    assert client.delete(f"/api/v1/n4-kanji/bookmarks/{bm.json()['id']}", headers=h).status_code == 200


def test_n4_reading_vocab_private_page_and_ai_kanji_sensei():
    h = _new_user()

    # Vocabulary builder returns real GENKI II textbook vocabulary
    vocab = client.get("/api/v1/n4-kanji/vocabulary?lesson_number=13", headers=h).json()
    assert vocab["total"] >= 40
    assert all(v["content_origin"] == "textbook" for v in vocab["vocabulary"])

    # Reading passage + textbook exercise for Lesson 13
    lessons = client.get("/api/v1/n4-kanji/lessons", headers=h).json()["lessons"]
    l13_id = lessons[0]["id"]
    reading = client.get(f"/api/v1/n4-kanji/lessons/{l13_id}/reading", headers=h).json()
    assert reading["lesson"]["reading_passage_jp"]
    assert len(reading["exercises"]) >= 1

    # Private GENKI II page image requires auth
    assert client.get("/api/v1/n4-kanji/pages/282/image").status_code == 401
    img = client.get("/api/v1/n4-kanji/pages/282/image", headers=h)
    assert img.status_code == 200
    assert img.headers["content-type"] == "image/png"

    # AI Kanji Sensei returns grounded GENKI II citations
    sensei = client.post(
        "/api/v1/n4-kanji/sensei",
        json={"mode": "compare_kanji", "message": "Compare 料 and 理 from Lesson 13"},
        headers=h,
    )
    assert sensei.status_code == 200
    sbody = sensei.json()
    assert len(sbody["citations"]) >= 2
    assert any(c["character"] == "料" and c["book_page"] == "274" for c in sbody["citations"])
