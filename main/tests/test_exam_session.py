"""Exam sessions of different students must stay isolated and protected."""
import json

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from main import exam_controller, exam_extra
from main.models import InterviewSession, Student, Survey, UserProfile
from main.persist import persist_session_from_payload
from main.services import GazeService

KEY = "shared_test"


@pytest.fixture
def survey(db):
    return Survey.objects.create(
        key=KEY, title="Спільний тест",
        control_questions=[{"text": "ПІБ", "time": 5}, {"text": "Q1", "time": 20}, {"text": "Q2", "time": 40}],
    )


@pytest.fixture(autouse=True)
def no_external_services(monkeypatch):
    """GPT and speech services are replaced: the answer text itself carries the score."""
    for module in (exam_controller, exam_extra):
        monkeypatch.setattr(module.audio_service, "play_tts", lambda *a, **k: None)
        monkeypatch.setattr(module.gpt_service, "score_answer", lambda q, a: (int(a.split()[-1]), "ok"))
        monkeypatch.setattr(
            module.gpt_service, "summarize_exam",
            lambda graded: ("Підсумок", round(sum(r["accuracy_score"] for r in graded) / len(graded)), 0),
        )


def start(client):
    response = client.post(reverse("exam_start", args=[KEY]))
    assert response.status_code == 200
    return response.json()["sid"]


def answer(client, text):
    return client.post(reverse("exam_answer", args=[KEY]), json.dumps({"answer": text}), content_type="application/json")


def add_frames(sid, looking, averted):
    service = GazeService()
    for i in range(looking + averted):
        service.increment_frame(sid, not_looking=i >= looking)


def test_interleaved_students_do_not_mix(survey):
    """30 virtual clients take the same test at once, one step each in turn."""
    n = 30
    clients = [Client() for _ in range(n)]
    sids = [start(c) for c in clients]
    assert len(set(sids)) == n
    for i, c in enumerate(clients):
        assert answer(c, f"Студент{i} Тест").json()["next_question"] == "Q1"
    for i, c in enumerate(clients):
        assert answer(c, f"відповідь {i}").json()["next_question"] == "Q2"
        add_frames(sids[i], looking=100 - i, averted=i)
    for i, c in enumerate(clients):
        data = answer(c, f"відповідь {i + 60}").json()
        assert data["done"] is True
        saved = InterviewSession.objects.get(pk=data["saved"]["session_id"])
        assert saved.student.last_name == f"Студент{i}"
        assert [a.answer for a in saved.answers.order_by("question_order")] == [f"відповідь {i}", f"відповідь {i + 60}"]
        assert saved.overall_accuracy == i + 30
        assert saved.gaze_not_looking_pct == pytest.approx(i)
    assert InterviewSession.objects.count() == n


def test_answer_needs_own_started_exam(survey):
    start(Client())
    assert answer(Client(), "Чужий Студент").status_code == 400


def test_question_times_kept_for_anonymous_student(survey):
    client = Client()
    start(client)
    assert answer(client, "Іван Петренко").json()["answer_time_sec"] == 20


def test_exam_gaze_counters_cannot_be_reset(survey):
    client = Client()
    sid = start(client)
    add_frames(sid, 1, 9)
    assert client.post(reverse("gaze_reset", args=[sid])).status_code == 403
    assert GazeService().get_stats(sid)["not_looking"] == 9


def test_manual_threshold_ignored_during_exam(survey):
    import cv2
    import numpy as np

    client = Client()
    sid = start(client)
    frame = cv2.imencode(".jpg", np.zeros((360, 640, 3), np.uint8))[1].tobytes()
    url = reverse("gaze_frame")
    exam = client.post(f"{url}?sid={sid}&manual=1&thresh=255", frame, content_type="image/jpeg").json()
    assert exam["manual"] is False and exam["thresh"] != 255
    page = client.post(f"{url}?sid=calibration&manual=1&thresh=255", frame, content_type="image/jpeg").json()
    assert page["manual"] is True and page["thresh"] == 255


def test_result_export_is_private(survey):
    owner = Client()
    start(owner)
    answer(owner, "Іван Петренко")
    answer(owner, "відповідь 80")
    url = reverse("exam_export_session", args=[answer(owner, "відповідь 90").json()["saved"]["session_id"]])
    assert owner.get(url).status_code == 200
    assert Client().get(url).status_code == 403

    for role, status in ((UserProfile.ROLE_STUDENT, 403), (UserProfile.ROLE_TEACHER, 200)):
        user = User.objects.create_user(f"user_{role}", password=None)
        UserProfile.objects.update_or_create(user=user, defaults={"role": role})
        client = Client()
        client.force_login(user)
        assert client.get(url).status_code == status


def test_student_cannot_submit_ready_scores(survey):
    payload = {"student": {"fullname": "Іван Петренко"}, "overall_accuracy": 100}
    response = Client().post(reverse("submit_interview", args=[KEY]), json.dumps(payload), content_type="application/json")
    assert response.status_code == 403
    assert InterviewSession.objects.count() == 0


def test_missing_frames_make_gaze_unreliable(survey):
    payload = {"student": {"first_name": "Іван", "last_name": "Петренко"}, "summary": {"overall_accuracy": 95}}
    service = GazeService()

    def finish(sid, frames, seconds):
        from datetime import timedelta
        from django.utils import timezone
        state = service.init_session(sid)
        state.update(frames=frames, start_ts=(timezone.now() - timedelta(seconds=seconds)).isoformat())
        service.save_session(sid, state)
        return persist_session_from_payload(KEY, payload, sid=sid)

    assert finish("exam-off", 0, 70)["gaze_reliable"] is False
    good = finish("exam-on", 190, 70)
    assert good["gaze_reliable"] is True and good["gaze_coverage_pct"] == pytest.approx(95, abs=2)


def test_namesakes_do_not_break_saving(survey):
    for _ in range(2):
        Student.objects.create(first_name="Іван", last_name="Петренко")
    payload = {"student": {"first_name": "Іван", "last_name": "Петренко"}, "summary": {}}
    assert persist_session_from_payload(KEY, payload, sid="exam-x")["session_id"]
