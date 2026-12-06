"""Zero-dependency GB/T 7714-2025 reference linter and Crossref DOI/retraction verifier."""

from .linter import CrossrefVerdict, RefIssue, RefReport, check_reference, check_references, extract_doi, verify_doi_crossref

__all__ = [
    "CrossrefVerdict",
    "RefIssue",
    "RefReport",
    "check_reference",
    "check_references",
    "extract_doi",
    "verify_doi_crossref",
]
__version__ = "0.1.0"
