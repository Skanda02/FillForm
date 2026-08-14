from __future__ import annotations

from typing import Any

from backend.services import autofill_service


class FakeElement:
    def __init__(
        self,
        tag: str,
        type_attr: str | None = None,
        value: str = "",
        text: str = "",
        selected: bool = False,
        options: list[FakeElement] | None = None,
    ):
        self.tag_name = tag
        self._type = type_attr
        self._value = value
        self.text = text
        self._selected = selected
        self._options = options or []
        self.cleared = False
        self.typed: str = ""
        self.clicks = 0

    def get_attribute(self, name: str) -> str | None:
        return {"type": self._type, "value": self._value, "text": self.text}.get(name)

    def is_selected(self) -> bool:
        return self._selected

    def click(self) -> None:
        self.clicks += 1
        self._selected = True

    def clear(self) -> None:
        self.cleared = True
        self._value = ""

    def send_keys(self, value: Any) -> None:
        self.typed = str(value)
        self._value = str(value)

    def find_elements(self, by: str, selector: str) -> list[FakeElement]:
        if by == "tag name":
            return self._options
        return []


class FakeDriver:
    def __init__(
        self,
        css_map: dict[str, list[FakeElement]] | None = None,
        label_controls: dict[str, FakeElement] | None = None,
    ):
        self.css_map = css_map or {}
        self.label_controls = label_controls or {}
        self.current_url = ""

    def get(self, url: str) -> None:
        self.current_url = url

    def find_elements(self, by: str, selector: str) -> list[FakeElement]:
        if by == "css selector":
            return self.css_map.get(selector, [])
        if by == "xpath":
            lowered = selector.lower()
            for keyword, element in self.label_controls.items():
                if keyword in lowered:
                    return [element]
            return []
        return []

    def find_element(self, by: str, selector: str) -> FakeElement:
        results = self.find_elements(by, selector)
        if results:
            return results[0]
        raise RuntimeError(f"no element for {by} {selector}")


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


def test_fill_element_text_input():
    element = FakeElement("input", type_attr="text")
    assert autofill_service._fill_element(element, "Jane Doe") is True
    assert element.cleared is True
    assert element.typed == "Jane Doe"


def test_fill_element_textarea():
    element = FakeElement("textarea")
    assert autofill_service._fill_element(element, "Python, JS") is True
    assert element.typed == "Python, JS"


def test_fill_element_select_by_value():
    element = FakeElement(
        "select",
        options=[
            FakeElement("option", value="cse", text="Computer Science"),
            FakeElement("option", value="ise", text="ISE"),
        ],
    )
    assert autofill_service._fill_element(element, "ISE") is True
    assert element._options[1]._selected is True


def test_fill_element_select_by_visible_text():
    element = FakeElement(
        "select",
        options=[FakeElement("option", value="cse", text="Computer Science")],
    )
    assert autofill_service._fill_element(element, "Computer Science") is True
    assert element._options[0]._selected is True


def test_fill_element_select_no_match_returns_false():
    element = FakeElement(
        "select",
        options=[FakeElement("option", value="cse", text="Computer Science")],
    )
    assert autofill_service._fill_element(element, "Mechanical") is False
    assert element._options[0]._selected is False


def test_fill_element_checkbox_clicked_when_unselected():
    element = FakeElement("input", type_attr="checkbox", value="yes")
    assert autofill_service._fill_element(element, "yes") is True
    assert element.clicks == 1
    assert element.is_selected() is True


def test_fill_element_radio_matching_value():
    element = FakeElement("input", type_attr="radio", value="female")
    assert autofill_service._fill_element(element, "Female") is True
    assert element.clicks == 1
    assert element.is_selected() is True


def test_fill_element_radio_nonmatching_value_returns_false():
    element = FakeElement("input", type_attr="radio", value="option-a")
    assert autofill_service._fill_element(element, "option-b") is False
    assert element.clicks == 0


def test_detect_form_fields_falls_back_to_label_text():
    skills = FakeElement("textarea")
    driver = FakeDriver(label_controls={"skills": skills})
    fields = autofill_service._detect_form_fields(driver)
    assert fields["skills"]["by"] == "xpath"
    assert fields["skills"]["tag"] == "textarea"


def test_start_autofill_fills_select_and_list_values(monkeypatch):
    profile = {
        "name": "Test User",
        "email": "test@example.com",
        "branch": "CSE",
        "skills": ["Python", "JavaScript"],
    }
    monkeypatch.setattr(autofill_service, "get_profile", lambda profile_id: profile)

    select = FakeElement(
        "select",
        options=[FakeElement("option", value="cse", text="CSE")],
    )
    skills = FakeElement("textarea")
    driver = FakeDriver(
        css_map={
            "input[name='name']": [FakeElement("input", type_attr="text")],
            "input[type='email']": [FakeElement("input", type_attr="email")],
        },
        label_controls={"branch": select, "skills": skills},
    )
    monkeypatch.setattr(autofill_service, "_get_driver", lambda: driver)

    result = autofill_service.start_autofill("https://example.com/form", "507f1f77bcf86cd799439011")
    assert result["started"] is True
    assert result["url"] == "https://example.com/form"
    assert result["filled"] == ["name", "email", "branch", "skills"]
    assert result["missing"] == []
    assert select._options[0]._selected is True
    assert skills.typed == "Python, JavaScript"
