from __future__ import annotations

import hashlib
from typing import Any

from .ai_insights import get_user_ai_quota_status


def _build_ai_session_token(request, user) -> str:
    """
    Returns a non-sensitive hash bound strictly to (user_id, Django session_key).
    Identical across all pages during one login session; rotates automatically on logout/login.
    """
    session = getattr(request, "session", None)
    sid = ""
    if session is not None:
        sid = session.session_key or ""
        if not sid:
            try:
                session.save()
                sid = session.session_key or ""
            except Exception:
                sid = ""
    raw = f"jc_ai_sess:{user.pk}:{sid}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]


def ai_quota_context(request) -> dict[str, Any]:
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {
            "ai_quota": {
                "enabled": False,
                "is_unlimited": False,
                "limit": 0,
                "used": 0,
                "remaining": 0,
                "is_exhausted": True,
                "badge_text": "0/0 calls",
                "wib_date": "",
                "resets_at_wib": "",
                "session_token": "",
            }
        }
    status = get_user_ai_quota_status(user)
    status["session_token"] = _build_ai_session_token(request, user)
    return {"ai_quota": status}
