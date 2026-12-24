"""
Per-student exam session identifiers and access rules for saved results.

The survey key identifies a test, not a student. Exam state and gaze counters
are therefore stored under a random id that is created on every exam start and
kept in the student's Django session.
"""
from __future__ import annotations

import uuid
from typing import Optional

EXAM_SID_PREFIX = "exam-"
_SID_MAP = "exam_sids"
_OWN_RESULTS = "exam_results"


def new_exam_sid(request, key: str) -> str:
    """Create a new exam session id for this browser session and remember it."""
    sid = f"{EXAM_SID_PREFIX}{uuid.uuid4().hex}"
    request.session[_SID_MAP] = {**request.session.get(_SID_MAP, {}), key: sid}
    return sid


def get_exam_sid(request, key: str) -> Optional[str]:
    """Return the id of the exam started in this browser session, if any."""
    return request.session.get(_SID_MAP, {}).get(key)


def is_exam_sid(sid: str) -> bool:
    """True for ids of graded exams (as opposed to the gaze calibration page)."""
    return str(sid).startswith(EXAM_SID_PREFIX)


def remember_result(request, session_id: int) -> None:
    """Let an anonymous student download the result they have just received."""
    request.session[_OWN_RESULTS] = [*request.session.get(_OWN_RESULTS, []), session_id]


def is_staff_user(user) -> bool:
    """True for teachers and administrators."""
    if not user.is_authenticated:
        return False
    profile = getattr(user, "profile", None)
    return user.is_superuser or bool(profile and (profile.is_admin or profile.is_teacher))


def can_view_result(request, session) -> bool:
    """Teachers and admins see every result, students only their own."""
    if is_staff_user(request.user) or session.id in request.session.get(_OWN_RESULTS, []):
        return True
    if not request.user.is_authenticated:
        return False
    return session.user_id == request.user.id or bool(
        session.student and session.student.user_id == request.user.id
    )
