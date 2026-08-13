from __future__ import annotations

import re

from backend.services.profile_service import get_profile
from database.models import get_submission

_FIELD_BOUNDARY = (
    r"(?:company|role|branches?|departments?|degree|qualification|batch|year|percentage|cgpa|gpa|"
    r"backlogs?|deadline|registration\s*link|eligibility|criteria|ctc|salary|skills?|location)"
)


def check_eligibility(submission_id: int, profile_id: str) -> dict:
    submission = get_submission(submission_id)
    if not submission:
        return {"eligible": False, "reasons": ["Submission not found"], "checked": False}

    profile = get_profile(profile_id)
    if not profile:
        return {"eligible": False, "reasons": ["Profile not found"], "checked": False}

    reasons = []
    eligible = True

    text = submission.get("text", "")

    batch_match = re.search(r"(?:batch|year)\s*[:=]?\s*(\d{4})", text, re.IGNORECASE)
    if batch_match:
        required_batch = batch_match.group(1)
        grad_year = str(profile.get("batch", ""))
        if grad_year and required_batch not in grad_year:
            eligible = False
            reasons.append(f"Batch mismatch: requires {required_batch}, you are {grad_year}")

    branches_match = re.search(
        rf"(?:branches?|departments?)\s*[:=]?\s*([^:=]+?)(?=\s+{_FIELD_BOUNDARY}\b|$)",
        text,
        re.IGNORECASE,
    )
    if branches_match:
        required_branches = [b.strip().upper() for b in branches_match.group(1).split(",")]
        user_branch = (profile.get("branch") or "").upper()
        if user_branch and required_branches and user_branch not in required_branches:
            eligible = False
            reasons.append(f"Branch mismatch: requires {', '.join(required_branches)}, you are {user_branch}")

    degree_match = re.search(
        rf"(?:degree|qualification)\s*[:=]?\s*([^:=]+?)(?=\s+{_FIELD_BOUNDARY}\b|$)",
        text,
        re.IGNORECASE,
    )
    if degree_match:
        required_degrees = [d.strip().upper() for d in degree_match.group(1).split(",")]
        user_degree = (profile.get("degree") or "").upper()
        if user_degree and required_degrees and user_degree not in required_degrees:
            eligible = False
            reasons.append(f"Degree mismatch: requires {', '.join(required_degrees)}, you have {user_degree}")

    pct_match = re.search(r"(?:percentage|cgpa|gpa)\s*[>=]+\s*(\d+(?:\.\d+)?)", text, re.IGNORECASE)
    if pct_match:
        required_pct = float(pct_match.group(1))
        if required_pct <= 10:
            required_pct *= 10
        user_cgpa = profile.get("percentage")
        if user_cgpa is not None:
            user_pct = float(user_cgpa) * 10 if float(user_cgpa) <= 10 else float(user_cgpa)
            if user_pct < required_pct:
                eligible = False
                reasons.append(f"CGPA below minimum: {user_pct} < {required_pct}")

    backlog_match = re.search(r"(?:no\s+backlog|active\s+backlog|backlog\s*[=:]\s*(\d+))", text, re.IGNORECASE)
    if backlog_match:
        rule = backlog_match.group(0).lower()
        if "no backlog" in rule:
            active_backlogs = profile.get("backlog_rule", 0)
            if active_backlogs and int(active_backlogs) > 0:
                eligible = False
                reasons.append(f"Active backlogs: {active_backlogs}")

    return {
        "eligible": eligible,
        "reasons": reasons if reasons else ["All criteria met"],
        "checked": True,
    }
