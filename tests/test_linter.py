import json
import unittest

from gbt7714_check import check_reference, check_references, extract_doi


class TestGbt7714Check(unittest.TestCase):
    def test_clean_gbt7714_2025_reference_passes(self):
        ref = "[1] 张三, 李四, 王五, 等. 学术论文质量核查方法研究[J]. 科技期刊研究, 2026, 37(4): 15–28. doi:10.1000/test.2026.01"
        r = check_reference(ref)
        self.assertEqual(r.status, "ok")
        self.assertEqual(r.issues, [])
        self.assertEqual(r.doi, "10.1000/test.2026.01")

    def test_detects_pdf_broken_doi_whitespace(self):
        ref = "[2] Smith J, Doe A. Sample study[J]. Nature, 2024, 625: 10–15. DOI: 10. 1038/s41586-024-00001-1"
        doi, had_space = extract_doi(ref)
        self.assertEqual(doi, "10.1038/s41586-024-00001-1")
        self.assertTrue(had_space)
        r = check_reference(ref)
        self.assertEqual(r.status, "error")
        self.assertTrue(any(i.code == "DOI_INTERNAL_WHITESPACE" for i in r.issues))

    def test_detects_missing_access_date_and_hyphen_and_et_al(self):
        ref = "[3] Chen W, Liu Y, Wang H, et al Open benchmark dataset[DS/OL]. 2025, 12(1): 15-28. https://example.org/ds"
        r = check_reference(ref)
        codes = {i.code for i in r.issues}
        self.assertIn("MISSING_ACCESS_DATE", codes)
        self.assertIn("PAGE_RANGE_HYPHEN", codes)
        self.assertIn("ET_AL_MISSING_DOT", codes)
        self.assertEqual(r.status, "error")

    def test_detects_cjk_mixed_et_al_and_missing_marker(self):
        ref = "[4] 赵六, 钱七, 孙八, et al. 中文论文示例. 2025."
        r = check_reference(ref)
        codes = {i.code for i in r.issues}
        self.assertIn("CJK_MIXED_ET_AL", codes)
        self.assertIn("MISSING_DOC_TYPE_MARKER", codes)

    def test_crossref_retraction_and_404_offline_mock(self):
        def fake_get(url: str, timeout: float):
            if "retracted" in url:
                payload = {
                    "message": {
                        "title": ["Sample Study"],
                        "issued": {"date-parts": [[2022]]},
                        "updated-by": [{"type": "retraction", "label": "Retraction", "DOI": "10.1000/ret.2024"}],
                    }
                }
                return 200, json.dumps(payload)
            return 404, "Resource not found."

        r_ret = check_reference(
            "[1] Doe J. Sample Study[J]. Med J, 2024, 1(1): 1–5. doi:10.1000/retracted.1",
            verify_crossref=True,
            http_get=fake_get,
        )
        codes_ret = {i.code for i in r_ret.issues}
        self.assertIn("DOI_RETRACTED", codes_ret)
        self.assertIn("CROSSREF_YEAR_MISMATCH", codes_ret)
        self.assertEqual(r_ret.status, "error")

        r_404 = check_reference(
            "[2] Fake A. Hallucinated Paper[J]. J Fake, 2025, 1: 1–2. doi:10.1000/does-not-exist",
            verify_crossref=True,
            http_get=fake_get,
        )
        self.assertTrue(any(i.code == "DOI_NOT_FOUND_CROSSREF" for i in r_404.issues))

    def test_multiline_batch(self):
        batch = "\n[1] A. Title[J]. J, 2025: 1–5.\n\n[2] B. Title[EB/OL]. https://example.com\n"
        reps = check_references(batch)
        self.assertEqual(len(reps), 2)
        self.assertEqual(reps[0].status, "ok")
        self.assertEqual(reps[1].status, "warn")


if __name__ == "__main__":
    unittest.main()
