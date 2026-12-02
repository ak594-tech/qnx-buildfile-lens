from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

from qnx_buildfile_lens.linter import lint_file, lint_text

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
CLI = ROOT / "qnx-buildfile-lens"


class LinterTests(unittest.TestCase):
    def ids(self, text: str) -> set[str]:
        return {item.rule_id for item in lint_text(text).findings}

    def test_synthetic_bootstrap_fixture(self) -> None:
        review = lint_file(FIXTURES / "synthetic_example.build")
        self.assertEqual(review.error_count, 0)
        self.assertEqual(review.architecture, {"processor": "fixture_cpu", "ifs_layout": "elf"})
        self.assertIsNotNone(review.bootstrap)
        assert review.bootstrap is not None
        self.assertEqual(review.bootstrap["startup_candidate"]["command"], "startup_probe_placeholder")
        self.assertIsNone(review.bootstrap["procnto_candidate"])
        self.assertEqual(len(review.inline_files), 2)

    def test_procnto_candidate_recognizes_invented_placeholder(self) -> None:
        # This token is invented to exercise the name-prefix rule, not a QNX command.
        text = (
            "[virtual=fixture_cpu,elf] .boot = {\n"
            " startup_probe_placeholder\n"
            " procnto_probe_placeholder --fixture-only\n}\n"
        )
        review = lint_text(text)
        assert review.bootstrap is not None
        self.assertIn("procnto_probe_placeholder", review.bootstrap["procnto_candidate"]["text"])

    def test_spaces_around_attribute_equals_are_reported(self) -> None:
        self.assertIn("QBL-ATTRIBUTE-EQUALS-SPACING", self.ids("[uid =0] file\n"))
        self.assertIn("QBL-ATTRIBUTE-EQUALS-SPACING", self.ids("[uid= 0] file\n"))

    def test_adjacent_attribute_groups_are_reported(self) -> None:
        finding_ids = self.ids("[uid=0] [gid=0] file\n")
        self.assertIn("QBL-ATTRIBUTE-GROUPING", finding_ids)

    def test_attribute_groups_separated_by_filename_are_not_reported(self) -> None:
        finding_ids = self.ids("[uid=7] file1 [uid=6] file2\n")
        self.assertNotIn("QBL-ATTRIBUTE-GROUPING", finding_ids)

    def test_unclosed_inline_file_is_reported(self) -> None:
        finding_ids = self.ids("[virtual=x86_64,elf] .boot = {\n startup-x\n")
        self.assertIn("QBL-INLINE-UNTERMINATED", finding_ids)

    def test_inline_content_must_start_on_next_line(self) -> None:
        finding_ids = self.ids(".boot = { startup-x\n}\n")
        self.assertIn("QBL-INLINE-SAME-LINE-CONTENT", finding_ids)

    def test_escaped_brace_is_not_flagged(self) -> None:
        finding_ids = self.ids(".script = {\n\\{ literal brace\n}\n")
        self.assertNotIn("QBL-INLINE-UNESCAPED-BRACE", finding_ids)

    def test_unescaped_brace_in_inline_content_is_reported(self) -> None:
        finding_ids = self.ids(".script = {\n{ literal brace\n}\n")
        self.assertIn("QBL-INLINE-UNESCAPED-BRACE", finding_ids)

    def test_virtual_attribute_inside_inline_content_is_ignored(self) -> None:
        review = lint_text(".script = {\n[virtual=armle,bin] literal text\n}\n")
        self.assertIsNone(review.architecture)
        self.assertNotIn("QBL-VIRTUAL-ATTRIBUTE-REVIEW", {f.rule_id for f in review.findings})

    def test_quoted_equals_brace_does_not_open_inline_file(self) -> None:
        review = lint_text('.note = "literal = { text"\n')
        finding_ids = {f.rule_id for f in review.findings}
        self.assertEqual(review.inline_files, [])
        self.assertNotIn("QBL-INLINE-SAME-LINE-CONTENT", finding_ids)
        self.assertNotIn("QBL-INLINE-UNTERMINATED", finding_ids)

    def test_implicit_architecture_is_informational_not_error(self) -> None:
        review = lint_text("[image=0x1000]\n")
        self.assertEqual(review.error_count, 0)
        self.assertIn("QBL-ARCHITECTURE-IMPLICIT", {f.rule_id for f in review.findings})
        self.assertIsNone(review.architecture)

    def test_invalid_virtual_attribute_finding_uses_its_source_line(self) -> None:
        review = lint_text("\n[virtual=not-a-format] file\n")
        finding = next(f for f in review.findings if f.rule_id == "QBL-VIRTUAL-ATTRIBUTE-REVIEW")
        self.assertEqual(finding.line, 2)

    def test_synthetic_invalid_fixture_exits_with_error(self) -> None:
        result = subprocess.run(
            [sys.executable, str(CLI), str(FIXTURES / "synthetic_invalid_syntax.build"), "--format", "json"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertGreater(payload["summary"]["errors"], 0)
        self.assertIn("QBL-ATTRIBUTE-GROUPING", {f["rule_id"] for f in payload["findings"]})

    def test_sarif_output_is_valid_json_with_locations(self) -> None:
        result = subprocess.run(
            [sys.executable, str(CLI), str(FIXTURES / "synthetic_example.build"), "--format", "sarif"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["version"], "2.1.0")
        self.assertIn("runs", payload)

    def test_missing_file_has_usage_error_exit_code(self) -> None:
        result = subprocess.run(
            [sys.executable, str(CLI), str(ROOT / "no-such-file.build")],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("file not found", result.stderr)


if __name__ == "__main__":
    unittest.main()
