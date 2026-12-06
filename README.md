# gbt7714-2025-check

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24890110.svg)](https://doi.org/10.5281/zenodo.24890110) [![PyPI version](https://img.shields.io/pypi/v/gbt7714-2025-check.svg)](https://pypi.org/project/gbt7714-2025-check/) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Zero-dependency Python library and CLI for linting **GB/T 7714—2025** academic references and verifying DOIs / retraction notices against the public **Crossref REST API**.

> **Prefer a zero-install, zero-upload browser tool?**
> - 中文版：[GB/T 7714—2025 参考文献体检与 Crossref 撤稿快检](https://qkclaw.com/tools/ref-quickcheck/) · [GB/T 7714—2025 新旧变化对照指南](https://qkclaw.com/guides/gbt7714-2025/)
> - English version: [Free Batch DOI & Retraction Checker](https://qkclaw.com/en/tools/doi-retraction-checker/) · [Citation & Retraction Audit Guide](https://qkclaw.com/en/guides/citation-retraction-audit/)

## What It Checks

1. **Broken PDF-copied DOIs (`DOI_INTERNAL_WHITESPACE`)**: catches stray spaces inside DOI prefixes/suffixes (e.g., `10. 1016/j.apenergy. 2024.123456`) that silently break hyperlink resolution.
2. **Online / Dataset Access Dates (`MISSING_ACCESS_DATE`)**: flags `[EB/OL]`, `[DS/OL]` (new in GB/T 7714—2025), and URL entries missing `[YYYY-MM-DD]`.
3. **Page-Range Typography (`PAGE_RANGE_HYPHEN`)**: flags ASCII hyphens (`15-28`) instead of standard en-dashes (`15–28`).
4. **Author Truncation Rules (`ET_AL_MISSING_DOT`, `CJK_MIXED_ET_AL`)**: enforces `et al.` with period for Western references and `等` for Chinese references.
5. **Document Type Markers (`MISSING_DOC_TYPE_MARKER`)**: checks presence of standard `[J]`, `[M]`, `[C]`, `[D]`, `[DS/OL]`, `[EB/OL]` markers.
6. **Optional Live Crossref Verification (`--verify-crossref`)**: flags hallucinated/dead DOIs (`404`), **Retraction** / **Expression of Concern** notices (`updated-by` / `update-to`), and publication-year mismatches.

## Quick Start

```bash
pip install gbt7714-2025-check
```

```bash
PYTHONPATH=src python3 -m gbt7714_check.cli --file refs.txt
# With live Crossref DOI & retraction verification:
PYTHONPATH=src python3 -m gbt7714_check.cli --file refs.txt --verify-crossref --json
```

Use in Python:

```python
from gbt7714_check import check_reference

rep = check_reference(
    "[1] Smith J, Doe A. Sample[J]. Nature, 2024: 10-15. DOI: 10. 1038/s41586-024-00001-1"
)
print(rep.status, [i.code for i in rep.issues])
# error ['DOI_INTERNAL_WHITESPACE', 'PAGE_RANGE_HYPHEN']
```

## License

MIT — see [LICENSE](LICENSE). Maintained by the QKCLAW Team.

## Citation

If you use `gbt7714-2025-check` in reference verification or editorial workflows, please cite:

> QKCLAW Team (2026). *gbt7714-2025-check: Deterministic GB/T 7714-2025 Reference Linter and Crossref DOI/Retraction Verifier* (Version 0.1.0). Zenodo. https://doi.org/10.5281/zenodo.24890110 (Concept DOI for all versions: https://doi.org/10.5281/zenodo.24890109)
