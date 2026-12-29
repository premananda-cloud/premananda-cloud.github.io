"""Checks run before anything is saved."""

import re
from datetime import date
from urllib.parse import urlparse

STATUSES = ("ongoing", "paused", "planned", "completed")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


class ValidationError(ValueError):
    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def _date(value, name, errors):
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        errors.append(f"{name} must be a date written YYYY-MM-DD")
        return None


def check_project(p):
    errors = []
    if not SLUG.fullmatch(p.get("slug") or ""):
        errors.append("slug must use lowercase letters, digits and single hyphens")
    if not (p.get("title") or "").strip():
        errors.append("title is required")
    status = p.get("status")
    if status not in STATUSES:
        errors.append(f"status must be one of: {', '.join(STATUSES)}")

    start = _date(p.get("start"), "start", errors)
    end = _date(p.get("end"), "end", errors)
    if not p.get("start"):
        errors.append("start date is required")
    if status == "completed" and not p.get("end"):
        errors.append("a completed project needs an end date")
    if status in STATUSES and status != "completed" and p.get("end"):
        errors.append(f"a project that is {status} cannot have an end date")
    if start and end and end < start:
        errors.append("end date is before start date")

    for link in p.get("links") or []:
        if not (link.get("label") or "").strip():
            errors.append("every link needs a label")
        url = urlparse(link.get("url") or "")
        if url.scheme not in ("http", "https") or not url.netloc:
            errors.append(f"link address is not a web URL: {link.get('url')!r}")

    if errors:
        raise ValidationError(errors)


def _web_url(value):
    url = urlparse(value)
    return url.scheme in ("http", "https") and bool(url.netloc)


def check_skill(skill):
    if not (skill.get("name") or "").strip():
        raise ValidationError(["name is required"])
    if "," in skill["name"]:
        raise ValidationError(["a skill name cannot contain a comma"])


def check_certification(cert):
    errors = []
    if not (cert.get("title") or "").strip():
        errors.append("title is required")
    _date(cert.get("date"), "date", errors)
    if cert.get("url") and not _web_url(cert["url"]):
        errors.append(f"link address is not a web URL: {cert['url']!r}")
    if errors:
        raise ValidationError(errors)


def check_settings(settings):
    email = settings.get("email", "")
    if email and not re.fullmatch(r"[^@\s?&]+@[^@\s?&]+\.[^@\s?&]+", email):
        raise ValidationError(["email does not look like an address"])
