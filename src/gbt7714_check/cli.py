"""CLI entry point for gbt7714-2025-check."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .linter import check_references


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="gbt7714-check",
        description="Deterministic GB/T 7714-2025 reference linter and Crossref DOI/retraction verifier.",
    )
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--file", default="", help="UTF-8 file containing one reference per line (reads stdin if omitted).")
    ap.add_argument("--verify-crossref", action="store_true", help="Resolve extracted DOIs against public Crossref REST API for 404/retraction checks.")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Emit structured JSON output.")
    args = ap.parse_args(argv)

    text = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    reports = check_references(text, verify_crossref=args.verify_crossref)
    errors = sum(1 for r in reports if r.status == "error")
    warns = sum(1 for r in reports if r.status == "warn")

    if args.as_json:
        print(
            json.dumps(
                {
                    "tool": "gbt7714-2025-check",
                    "version": __version__,
                    "checked": len(reports),
                    "errors": errors,
                    "warnings": warns,
                    "results": [r.to_dict() for r in reports],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for r in reports:
            doi_s = f" | DOI={r.doi}" if r.doi else ""
            print(f"[{r.index}] {r.status.upper():5s}{doi_s} | {r.raw[:90]}")
            for iss in r.issues:
                print(f"      - ({iss.severity.upper()}:{iss.code}) {iss.message}")
        print(f"Summary: checked={len(reports)}, errors={errors}, warnings={warns}")

    return 1 if errors > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
