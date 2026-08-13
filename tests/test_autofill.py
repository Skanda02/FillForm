from __future__ import annotations

from backend.services import autofill_service


def test_start_autofill_profile_not_found():
    result = autofill_service.start_autofill("https://example.com/form", "507f1f77bcf86cd799439011")
    assert result == {"error": "Profile not found", "started": False}


def test_get_form_state_before_start():
    autofill_service.close_browser()
    state = autofill_service.get_form_state()
    assert state == {"url": None, "filled": [], "missing": [], "total_fields": 0}


def test_close_browser_when_no_browser_running():
    autofill_service.close_browser()
    assert autofill_service.close_browser() == {"closed": True}
