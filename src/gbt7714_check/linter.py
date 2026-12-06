"""Core GB/T 7714-2025 deterministic format linter and optional Crossref DOI / retraction checker.

Python 3.9+ standard library only (zero third-party dependencies).
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

# Standard GB/T 7714-2025 document type / carrier markers (including [DS/OL] for datasets)
_DOC_MARKER_RE = re.compile(
    r"\[(?:J|M|C|N|D|R|S|P|DB|CP|EB|A|Z|CM|DS|G|K|MT|OL)(?:/(?:MT|DK|CD|OL))?\]"
)
_ONLINE_MARKER_RE = re.compile(r"\[(?:EB|DS|DB|CP|J|M|R|S|N)/OL\]|https?://", re.I)
_ACCESS_DATE_RE = re.compile(r"\[\d{4}-\d{2}-\d{2}\]")
_CLEAN_DOI_RE = re.compile(r"(?i)\b(10\.\d{4,9}/[^\s\"'<>\]）)]+)")
# Page range with ASCII hyphen instead of en-dash (e.g., ": 15-28." or ": e12-e18")
_HYPHEN_PAGE_RE = re.compile(r"(?<=[:：,])\s*(?:[A-Za-z]?\d+)\s*-\s*(?:[A-Za-z]?\d+)\b")
# Missing period after "et al"
_ET_AL_NO_DOT_RE = re.compile(r"\bet\s+al(?![.\w])", re.I)
_HAS_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")

_RETRACTION_TYPES = {"retraction", "retracted", "withdrawal", "expression_of_concern", "expression-of-concern"}


@dataclass
class RefIssue:
    code: str
    severity: str  # "error" | "warn"
    message: str


@dataclass
class CrossrefVerdict:
    doi: str
    exists: bool
    status: str  # "ok" | "retracted" | "concern" | "not_found" | "error"
    title: str = ""
    year: int | None = None
    retraction_notices: list[str] = field(default_factory=list)
    year_mismatch: bool = False
    error: str = ""


@dataclass
class RefReport:
    index: int
    raw: str
    doi: str | None
    issues: list[RefIssue]
    crossref: CrossrefVerdict | None = None
    status: str = "ok"  # "ok" | "warn" | "error"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def extract_doi(line: str) -> tuple[str | None, bool]:
    """Return (normalized_doi, had_internal_space).

    Detects PDF copy-paste whitespace inside a DOI prefix/suffix so editors can fix broken links.
    """
    m_prefix_space = re.search(r"(?i)\b10\.\s+(\d{4,9}/[^\s\"'<>\]）)]+)", line)
    if m_prefix_space:
        cleaned = ("10." + m_prefix_space.group(1)).rstrip(".,;)")
        return cleaned, True

    m_tail_space = re.search(r"(?i)\b(10\.\d{4,9}/)\s+([A-Za-z0-9._;()/-]+)", line)
    if m_tail_space:
        cleaned = (m_tail_space.group(1) + m_tail_space.group(2)).rstrip(".,;)")
        return cleaned, True

    m_mid_space = re.search(r"(?i)\b(10\.\d{4,9}/[A-Za-z0-9._;()/-]+\.)\s+(\d{4}[A-Za-z0-9._;()/-]*)", line)
    if m_mid_space:
        cleaned = (m_mid_space.group(1) + m_mid_space.group(2)).rstrip(".,;)")
        return cleaned, True

    m = _CLEAN_DOI_RE.search(line)
    if not m:
        return None, False
    doi = m.group(1).rstrip(".,;)")
    return doi, False


def verify_doi_crossref(
    doi: str,
    *,
    cited_years: list[int] | None = None,
    timeout: float = 10.0,
    mailto: str = "hello@qkclaw.com",
    http_get: Callable[[str, float], tuple[int, str]] | None = None,
) -> CrossrefVerdict:
    """Resolve DOI via Crossref public REST API and inspect updated-by/update-to retraction signals."""
    url = f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}"
    if http_get is None:
        def _default_get(u: str, t: float) -> tuple[int, str]:
            req = urllib.request.Request(
                u,
                headers={"User-Agent": f"gbt7714-2025-check/0.1.0 (mailto:{mailto})"},
            )
            try:
                with urllib.request.urlopen(req, timeout=t) as resp:
                    return resp.status, resp.read().decode("utf-8", errors="replace")
            except urllib.error.HTTPError as e:
                return e.code, e.read().decode("utf-8", errors="replace")
        http_get = _default_get

    try:
        status_code, body = http_get(url, timeout)
    except Exception as e:
        return CrossrefVerdict(doi=doi, exists=False, status="error", error=str(e))

    if status_code == 404:
        return CrossrefVerdict(doi=doi, exists=False, status="not_found")
    if status_code != 200:
        return CrossrefVerdict(doi=doi, exists=False, status="error", error=f"HTTP {status_code}")

    try:
        msg = json.loads(body).get("message", {})
    except Exception as e:
        return CrossrefVerdict(doi=doi, exists=False, status="error", error=f"Invalid JSON: {e}")

    titles = msg.get("title") or []
    title = titles[0] if titles and isinstance(titles[0], str) else ""
    year: int | None = None
    for k in ("published-print", "published-online", "issued", "created"):
        parts = (msg.get(k) or {}).get("date-parts") or []
        if parts and parts[0] and isinstance(parts[0][0], int):
            year = parts[0][0]
            break

    notices: list[str] = []
    status = "ok"
    for upd in (msg.get("updated-by") or []) + (msg.get("update-to") or []):
        if not isinstance(upd, dict):
            continue
        u_type = str(upd.get("type") or "").strip().lower()
        u_label = str(upd.get("label") or "").strip().lower()
        u_doi = str(upd.get("DOI") or "").strip()
        if "retract" in u_type or "retract" in u_label or "withdraw" in u_type or "withdraw" in u_label:
            status = "retracted"
            notices.append(f"{upd.get('label') or upd.get('type')}: {u_doi}")
        elif "concern" in u_type or "concern" in u_label or u_type in _RETRACTION_TYPES:
            if status != "retracted":
                status = "concern"
            notices.append(f"{upd.get('label') or upd.get('type')}: {u_doi}")

    if "retracted:" in title.lower() or title.lower().startswith("retraction:"):
        status = "retracted"
        notices.append("Title carries retraction prefix")

    year_mismatch = bool(year and cited_years and year not in cited_years)
    return CrossrefVerdict(
        doi=doi,
        exists=True,
        status=status,
        title=title,
        year=year,
        retraction_notices=notices,
        year_mismatch=year_mismatch,
    )


def check_reference(
    line: str,
    *,
    index: int = 1,
    verify_crossref: bool = False,
    http_get: Callable[[str, float], tuple[int, str]] | None = None,
) -> RefReport:
    """Lint a single GB/T 7714-2025 reference line and optionally verify its DOI via Crossref."""
    raw = line.strip()
    issues: list[RefIssue] = []

    doi, had_doi_space = extract_doi(raw)
    if had_doi_space and doi:
        issues.append(
            RefIssue(
                "DOI_INTERNAL_WHITESPACE",
                "error",
                f"DOI contains stray internal whitespace (common PDF copy-paste bug); normalized candidate: {doi}",
            )
        )

    if not _DOC_MARKER_RE.search(raw):
        issues.append(
            RefIssue(
                "MISSING_DOC_TYPE_MARKER",
                "warn",
                "Missing GB/T 7714-2025 document type marker (e.g., [J], [M], [C], [D], [DS/OL], [EB/OL]).",
            )
        )

    if _ONLINE_MARKER_RE.search(raw) and not _ACCESS_DATE_RE.search(raw):
        issues.append(
            RefIssue(
                "MISSING_ACCESS_DATE",
                "warn",
                "Online resource or dataset ([EB/OL]/[DS/OL]/URL) is missing bracketed access date [YYYY-MM-DD].",
            )
        )

    if _HYPHEN_PAGE_RE.search(raw):
        issues.append(
            RefIssue(
                "PAGE_RANGE_HYPHEN",
                "warn",
                "Page range uses ASCII hyphen '-' instead of GB/T 7714 en-dash '–' (e.g., 15–28).",
            )
        )

    if _ET_AL_NO_DOT_RE.search(raw):
        issues.append(
            RefIssue(
                "ET_AL_MISSING_DOT",
                "error",
                "'et al' is missing its required trailing period (must be 'et al.').",
            )
        )

    if _HAS_CJK_RE.search(raw) and re.search(r"\bet\s+al\.?", raw, re.I):
        issues.append(
            RefIssue(
                "CJK_MIXED_ET_AL",
                "warn",
                "Chinese-language reference uses English 'et al.' instead of Chinese '等'.",
            )
        )

    cr_verdict: CrossrefVerdict | None = None
    if verify_crossref and doi:
        cited_years = [int(y) for y in _YEAR_RE.findall(raw)]
        cr_verdict = verify_doi_crossref(doi, cited_years=cited_years, http_get=http_get)
        if cr_verdict.status == "not_found":
            issues.append(RefIssue("DOI_NOT_FOUND_CROSSREF", "error", f"DOI {doi} returned 404 Not Found on Crossref (possible hallucinated or typo DOI)."))
        elif cr_verdict.status == "retracted":
            issues.append(RefIssue("DOI_RETRACTED", "error", f"Cited DOI {doi} is flagged as RETRACTED on Crossref: {'; '.join(cr_verdict.retraction_notices)}"))
        elif cr_verdict.status == "concern":
            issues.append(RefIssue("DOI_EXPRESSION_OF_CONCERN", "warn", f"Cited DOI {doi} carries an Expression of Concern on Crossref."))
        elif cr_verdict.status == "error":
            issues.append(RefIssue("CROSSREF_LOOKUP_ERROR", "warn", f"Crossref lookup failed for {doi}: {cr_verdict.error}"))
        if cr_verdict.exists and cr_verdict.year_mismatch:
            issues.append(RefIssue("CROSSREF_YEAR_MISMATCH", "warn", f"Crossref publication year ({cr_verdict.year}) does not match year(s) in citation text ({cited_years})."))

    status = "ok"
    if any(i.severity == "error" for i in issues):
        status = "error"
    elif any(i.severity == "warn" for i in issues):
        status = "warn"

    return RefReport(index=index, raw=raw, doi=doi, issues=issues, crossref=cr_verdict, status=status)


def check_references(
    text: str,
    *,
    verify_crossref: bool = False,
    http_get: Callable[[str, float], tuple[int, str]] | None = None,
) -> list[RefReport]:
    """Check a multi-line reference list (skips blank lines)."""
    reports: list[RefReport] = []
    idx = 0
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        idx += 1
        reports.append(check_reference(line, index=idx, verify_crossref=verify_crossref, http_get=http_get))
    return reports
