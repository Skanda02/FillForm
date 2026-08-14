"""Browser auto-fill service for FillForm."""

from __future__ import annotations

import contextlib
import logging
from typing import Any

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver

from backend.services.profile_service import get_profile

log = logging.getLogger(__name__)

_driver: WebDriver | None = None
_current_url: str | None = None
_filled: list[str] = []
_missing: list[str] = []
_total_fields: int = 0

FIELD_SELECTORS: dict[str, list[str]] = {
    "name": ["input[name='name']", "input[id*='name']", "input[placeholder*='Name']"],
    "email": ["input[type='email']", "input[name='email']", "input[id*='email']"],
    "phone": ["input[type='tel']", "input[name='phone']", "input[id*='phone']", "input[name='mobile']"],
    "college": [
        "input[name='college']",
        "input[id*='college']",
        "input[placeholder*='College']",
        "input[name='institution']",
    ],
    "usn": ["input[name='usn']", "input[id*='usn']", "input[placeholder*='USN']"],
    "branch": ["input[name='branch']", "input[id*='branch']", "select[name='branch']", "select[id*='branch']"],
    "degree": ["input[name='degree']", "input[id*='degree']", "select[name='degree']", "select[id*='degree']"],
    "cgpa": [
        "input[name='cgpa']",
        "input[id*='cgpa']",
        "input[name='gpa']",
        "input[placeholder*='CGPA']",
        "input[placeholder*='GPA']",
    ],
    "skills": [
        "textarea[name='skills']",
        "input[name='skills']",
        "textarea[id*='skills']",
        "input[placeholder*='Skills']",
    ],
    "interests": [
        "textarea[name='interests']",
        "input[name='interests']",
        "textarea[id*='interests']",
        "input[placeholder*='Interests']",
    ],
}

PROFILE_FIELD_MAP: dict[str, str | None] = {
    "name": "name",
    "email": "email",
    "phone": "phone",
    "college": "college",
    "usn": "usn",
    "branch": "branch",
    "degree": "degree",
    "cgpa": "overall_cgpa",
    "skills": "skills",
    "interests": "interests",
}

LABEL_KEYWORDS: dict[str, list[str]] = {
    "name": ["full name", "your name", "name"],
    "email": ["email", "e-mail"],
    "phone": ["phone", "mobile", "contact number"],
    "college": ["college", "institution", "university"],
    "usn": ["usn", "university seat number"],
    "branch": ["branch", "department"],
    "degree": ["degree", "qualification"],
    "cgpa": ["cgpa", "gpa", "percentage"],
    "skills": ["skills", "technologies"],
    "interests": ["interests", "hobbies"],
}


def _get_driver() -> WebDriver:
    global _driver
    if _driver is None:
        options = Options()
        options.add_argument("--start-maximized")
        _driver = webdriver.Chrome(options=options)
    return _driver


def _label_control_xpath(keyword: str) -> str:
    kw = keyword.lower()
    translated = "translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')"
    return (
        f"//label[contains({translated}, '{kw}')]/following-sibling::*[1][self::input "
        f"or self::select or self::textarea] | "
        f"//input[@id=(//label[contains({translated}, '{kw}')]/@for)] | "
        f"//select[@id=(//label[contains({translated}, '{kw}')]/@for)] | "
        f"//textarea[@id=(//label[contains({translated}, '{kw}')]/@for)]"
    )


def _field_info(element: Any, by: str, selector: str) -> dict[str, Any]:
    return {
        "tag": element.tag_name,
        "by": by,
        "selector": selector,
        "current_value": element.get_attribute("value") or "",
    }


def _detect_form_fields(driver: WebDriver) -> dict[str, dict[str, Any]]:
    fields: dict[str, dict[str, Any]] = {}
    for field_name, selectors in FIELD_SELECTORS.items():
        for selector in selectors:
            elements = driver.find_elements(By.CSS_SELECTOR, selector)
            if elements:
                fields[field_name] = _field_info(elements[0], "css", selector)
                break
        else:
            for keyword in LABEL_KEYWORDS.get(field_name, [field_name]):
                xpath = _label_control_xpath(keyword)
                elements = driver.find_elements(By.XPATH, xpath)
                if elements:
                    fields[field_name] = _field_info(elements[0], "xpath", xpath)
                    break
    return fields


def _select_option(element: Any, value: Any) -> bool:
    target = str(value).strip().lower()
    for option in element.find_elements(By.TAG_NAME, "option"):
        option_value = (option.get_attribute("value") or "").strip().lower()
        option_text = (option.text or "").strip().lower()
        if target and (option_value == target or option_text == target):
            if not option.is_selected():
                option.click()
            return True
    return False


def _toggle_input(element: Any, value: Any) -> bool:
    option_value = (element.get_attribute("value") or "").strip().lower()
    target = str(value).strip().lower()
    if option_value and target and target not in option_value and option_value not in target:
        return False
    if not element.is_selected():
        element.click()
    return True


def _fill_element(element: Any, value: Any) -> bool:
    tag = element.tag_name.lower()
    type_attr = (element.get_attribute("type") or "").lower()

    if tag == "select":
        return _select_option(element, value)

    if tag == "input" and type_attr in {"checkbox", "radio"}:
        return _toggle_input(element, value)

    element.clear()
    element.send_keys(str(value))
    return True


def start_autofill(url: str, profile_id: str) -> dict[str, Any]:
    global _current_url, _filled, _missing, _total_fields

    profile = get_profile(profile_id)
    if not profile:
        return {"error": "Profile not found", "started": False}

    driver = _get_driver()
    driver.get(url)
    _current_url = driver.current_url

    fields = _detect_form_fields(driver)
    _total_fields = len(fields)
    _filled = []
    _missing = []

    for field_name, field_info in fields.items():
        profile_key = PROFILE_FIELD_MAP.get(field_name)
        value = profile.get(profile_key) if profile_key else None
        if value is None:
            _missing.append(field_name)
            continue

        if isinstance(value, list):
            value = ", ".join(str(item) for item in value)

        try:
            by = By.XPATH if field_info["by"] == "xpath" else By.CSS_SELECTOR
            element = driver.find_element(by, field_info["selector"])
            if _fill_element(element, value):
                _filled.append(field_name)
            else:
                _missing.append(field_name)
        except Exception:
            _missing.append(field_name)

    return {
        "started": True,
        "url": _current_url,
        "filled": _filled,
        "missing": _missing,
        "total_fields": _total_fields,
    }


def get_form_state() -> dict[str, Any]:
    return {
        "url": _current_url,
        "filled": _filled,
        "missing": _missing,
        "total_fields": _total_fields,
    }


def close_browser() -> dict[str, Any]:
    global _driver, _current_url, _filled, _missing, _total_fields
    if _driver is not None:
        with contextlib.suppress(Exception):
            _driver.quit()
        _driver = None
    _current_url = None
    _filled = []
    _missing = []
    _total_fields = 0
    return {"closed": True}
