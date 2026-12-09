from __future__ import annotations

from typing import Any

from .ai_insights import get_user_ai_quota_status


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
            }
        }
    return {"ai_quota": get_user_ai_quota_status(user)}
