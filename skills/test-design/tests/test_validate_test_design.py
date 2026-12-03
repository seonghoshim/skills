from __future__ import annotations

import importlib.util
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/validate_test_design.py"
SPEC = importlib.util.spec_from_file_location("validate_test_design", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def spec_text(*acs: str, legacy: bool = True) -> str:
    rows = ["# 스펙: 예제", ""]
    if legacy:
        rows = ["# 스펙: F-002 \u2014 예제", "", "- 기능 ID: F-002", ""]
    rows.extend(["## 3. 완료의 정의", ""])
    rows.extend(f"- **{ac}:** 기대 결과 {ac}" for ac in acs)
    return "\n".join(rows) + "\n"


def vitest_case(ac: str, *, title_ac: str | None = None) -> str:
    title_ac = title_ac or ac
    return f'''  /**
   * @feature F-002
   * @ac {ac}
   * @given 유효한 전제가 있다
   * @when 사용자가 행동한다
   * @then 기대 결과를 확인한다
   */
  it.todo("[{title_ac}] 기대 결과를 확인한다");
'''


def change_design_text() -> str:
    return """# 테스트 변경 설계: F-002

## 테스트 설계

- 기능: F-002
- 변경 이유: 복구 조건에 대한 검증을 보완한다
- 검증 경계: 기존 Mock 경계를 유지한다

### 변경: 실패 후 재시도한다

- AC: AC-001
- 검증 수준: vitest
- 대상: src/example.test.ts#재시도
- Given: 조회가 실패했다
- When: 재시도한다
- Then: 같은 작업의 결과를 조회한다
- 변경 내용: 재시도 대상이 같은 작업인지 확인한다

### 변경 후 AC 연결

- AC-001: src/example.test.ts#재시도

## 참고 근거

- 기준: 현재 테스트
"""

def skeleton_design_text(file: str, case: str, runner: str) -> str:
    return f"""## 테스트 설계

- Spec: docs/specs/features/job-retry.md
- 검증 경계: 실제 응답 분류를 확인한다

### 추가: 실패 후 종료 상태를 알린다

- AC: AC-001
- 검증 수준: 단위 테스트
- 실행 도구: {runner}
- 대상: {file}#{case}
- Given: 처리에 실패했다
- When: 결과를 반환한다
- Then: 실패 종료 상태를 알린다
"""


EXECUTABLE = '''import { describe, it, expect } from "vitest";
import { retry } from "./model";
describe("F-002 — 재시도", () => {
  it("[AC-001] 같은 작업을 재시도한다", () => {
    expect(retry("job-1")).toBe("job-1");
  });
});
'''


class ValidateTestDesignTests(unittest.TestCase):
    def run_validation(
        self, spec: str, files: dict[str, str], required_runners=None, change_design_text=None,
        follow_up_text=None, *, feature_id="F-002", spec_file="docs/specs/features/F-002.md",
        skeleton_design_text=None,
    ):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec_path = root / spec_file
            spec_path.parent.mkdir(parents=True)
            spec_path.write_text(spec, encoding="utf-8")
            test_paths = []
            for filename, text in files.items():
                path = root / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
                test_paths.append(Path(filename))
            before = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
            result = MODULE.validate(
                root=root,
                spec=Path(spec_file),
                feature_id=feature_id,
                test_files=test_paths,
                required_runners=required_runners,
                change_design_text=change_design_text,
                follow_up_text=follow_up_text,
                skeleton_design_text=skeleton_design_text,
            )
            after = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
            self.assertEqual(before, after, "validator must not modify its inputs")
            return result

    def test_common_skeleton_links_acs_across_project_runners(self):
        spec = spec_text("AC-001", "AC-002", legacy=False)
        for file, case, runner, source in (
            ("tests/test_job.py", "test_failure_status", "pytest", "def test_failure_status():\n    pass\n"),
            ("src/job.test.ts", "실패 상태", "vitest", 'it.todo("실패 상태");\n'),
        ):
            with self.subTest(runner=runner):
                design = skeleton_design_text(file, case, runner)
                design += "\n### 후속 Test 인계\n\n- AC-002: 실제 환경에서 연결 실패를 확인한다.\n"
                inputs = {"skeleton_design_text": design, "feature_id": None,
                          "spec_file": "docs/specs/features/job-retry.md", "required_runners": [runner]}
                result = self.run_validation(spec, {file: source}, **inputs)
                self.assertEqual(result["status"], "PASS")
                self.assertEqual(result["validation_kind"], "skeleton-design")
                self.assertEqual(result["referenced_ac_ids"], ["AC-001", "AC-002"])
                self.assertEqual(result["cases"][0]["target"], f"{file}#{case}")
                self.assertIn("skeleton-case-binding", result["semantic_checks_required"])
                self.assertNotEqual(result["aggregate_digest"], self.run_validation(
                    spec, {file: source + "\n"}, **inputs,
                )["aggregate_digest"])

    def test_common_skeleton_fails_for_missing_unknown_and_unbound_cases(self):
        file = "tests/test_job.py"
        design = skeleton_design_text(file, "test_failure_status", "pytest")
        for text, issue in (
            (design, "missing-ac-coverage"),
            (design.replace("AC-001", "AC-999"), "invalid-case-ac"),
            (design.replace(file, "tests/missing.py"), "unbound-skeleton-file"),
            (design.replace("#test_failure_status", ""), "invalid-skeleton-target"),
            (design.replace("### 추가:", "### 제거:"), "invalid-skeleton-action"),
        ):
            with self.subTest(issue=issue):
                result = self.run_validation(
                    spec_text("AC-001", "AC-002", legacy=False),
                    {file: "def test_failure_status():\n    pass\n"},
                    feature_id=None, spec_file="docs/specs/features/job-retry.md", skeleton_design_text=text,
                )
                self.assertEqual(result["status"], "FAIL")
                self.assertIn(issue, {finding["code"] for finding in result["issues"]})

    def test_common_skeleton_cli_supports_follow_up_without_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "spec.md").write_text(spec_text("AC-001", legacy=False), encoding="utf-8")
            design = "## 테스트 설계\n\n- Spec: spec.md\n\n### 후속 Test 인계\n\n- AC-001: 실제 환경에서 연결을 확인한다.\n"
            output = io.StringIO()
            with contextlib.redirect_stdout(output), patch.object(MODULE.sys, "stdin", io.StringIO(design)):
                code = MODULE.main(["--root", str(root), "--spec", "spec.md", "--skeleton-design-stdin", "--json"])
            result = json.loads(output.getvalue())
            self.assertEqual(code, 0)
            self.assertEqual(result["test_files"], [])
            self.assertEqual(result["follow_up_ac_ids"], ["AC-001"])

    def test_skeleton_without_feature_id_binds_spec_and_reports_missing_ac(self):
        spec = spec_text("AC-001", legacy=False)
        case = vitest_case("AC-001").replace("   * @feature F-002\n", "")
        files = {"src/example.test.ts": case}
        inputs = {"feature_id": None, "spec_file": "docs/specs/features/job-retry.md"}
        initial = self.run_validation(spec, files, **inputs)
        self.assertEqual(initial["status"], "PASS")
        self.assertEqual(initial["spec"], inputs["spec_file"])
        revised = self.run_validation(spec + "\n변경된 기대 동작\n", files, **inputs)
        self.assertNotEqual(initial["aggregate_digest"], revised["aggregate_digest"])
        moved = self.run_validation(spec, files, feature_id=None, spec_file="docs/specs/features/job-restore.md")
        self.assertNotEqual(initial["aggregate_digest"], moved["aggregate_digest"])
        missing = self.run_validation(spec + "\n- **AC-002:** 추가 기대 결과\n", files, **inputs)
        self.assertEqual(missing["status"], "FAIL")
        self.assertEqual(missing["missing_ac_ids"], ["AC-002"])

    def test_change_design_without_feature_id_requires_matching_spec_path(self):
        spec = spec_text("AC-001", legacy=False)
        spec_path = "docs/specs/features/job-retry.md"
        design = change_design_text().replace("- 기능: F-002", f"- Spec: {spec_path}")
        files = {"src/example.test.ts": EXECUTABLE}
        passed = self.run_validation(spec, files, feature_id=None, spec_file=spec_path, change_design_text=design)
        self.assertEqual(passed["status"], "PASS")
        different = design.replace(spec_path, "docs/specs/features/other.md")
        failed = self.run_validation(spec, files, feature_id=None, spec_file=spec_path, change_design_text=different)
        self.assertEqual(failed["status"], "FAIL")
        self.assertIn("design-spec-mismatch", {issue["code"] for issue in failed["issues"]})

    def test_passes_complete_vitest_skeleton(self):
        test_file = '''import { describe, it } from "vitest";

describe("F-002 — 사용자가 결과를 확인한다", () => {
''' + vitest_case("AC-001") + vitest_case("AC-002") + "});\n"
        result = self.run_validation(
            spec_text("AC-001", "AC-002"),
            {"src/features/example.test.ts": test_file},
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["covered_ac_ids"], ["AC-001", "AC-002"])
        self.assertTrue(result["aggregate_digest"].startswith("sha256:"))

    def test_fails_missing_ac_coverage(self):
        test_file = '''import { describe, it } from "vitest";
describe("F-002 — 사용자가 결과를 확인한다", () => {
''' + vitest_case("AC-001") + "});\n"
        result = self.run_validation(
            spec_text("AC-001", "AC-002"),
            {"src/features/example.test.ts": test_file},
        )
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("AC-002", result["missing_ac_ids"])

    def test_reports_missing_and_mismatched_case_ac(self):
        no_ac = vitest_case("AC-001").replace("   * @ac AC-001\n", "")
        mismatch = vitest_case("AC-001", title_ac="AC-002")
        for skeleton, expected in (
            (no_ac, "missing-case-ac"),
            (mismatch, "case-ac-mismatch"),
        ):
            with self.subTest(expected=expected):
                result = self.run_validation(
                    spec_text("AC-001", "AC-002"), {"src/example.test.ts": skeleton},
                )
                self.assertEqual(result["status"], "FAIL")
                self.assertIn(expected, {issue["code"] for issue in result["issues"]})

    def test_initial_design_tracks_vitest_and_follow_up_separately(self):
        skeleton = 'import { describe, it } from "vitest";\n'
        skeleton += 'describe("F-002 결과 확인", () => {\n' + vitest_case("AC-001") + "});\n"
        files = {"src/example.test.ts": skeleton}
        handoff = "- AC-002: 작업 상세 직접 진입과 새로고침 후 같은 작업을 표시한다. API는 Mock한다.\n"
        result = self.run_validation(
            spec_text("AC-001", "AC-002"), files, required_runners=["vitest"],
            follow_up_text=handoff,
        )
        revised = self.run_validation(
            spec_text("AC-001", "AC-002"), files, required_runners=["vitest"],
            follow_up_text=handoff.replace("Mock한다", "테스트 Gateway에 연결한다"),
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["covered_ac_ids"], ["AC-001"])
        self.assertEqual(result["follow_up_ac_ids"], ["AC-002"])
        self.assertNotEqual(result["aggregate_digest"], revised["aggregate_digest"])

    def test_follow_up_records_ac_links_without_checking_legacy_runner(self):
        handoff = "- AC-001: 브라우저에서 상세 주소로 바로 이동한다.\n"
        valid = self.run_validation(
            spec_text("AC-001"), {}, required_runners=["playwright"], follow_up_text=handoff,
        )
        self.assertEqual(valid["status"], "PASS")
        self.assertEqual(valid["follow_up_ac_ids"], ["AC-001"])
        self.assertNotIn("missing_runners", valid)
        invalid = self.run_validation(
            spec_text("AC-001"), {}, follow_up_text=handoff + "- AC-999: 다른 동작\n",
        )
        self.assertEqual(invalid["status"], "FAIL")
        self.assertIn("invalid-follow-up-ac", {issue["code"] for issue in invalid["issues"]})

    def test_change_design_can_update_follow_up_without_changing_cases(self):
        original = change_design_text()
        handoff = """### 후속 Test 인계

- AC-002: 주소 재진입 후 같은 작업을 확인한다. API 응답은 Mock한다.

"""
        design = original[:original.index("### 변경:")] + handoff
        design += original[original.index("### 변경 후 AC 연결"):]
        design = design.replace("## 참고 근거", "- AC-002: 후속 Test 인계\n\n## 참고 근거")
        result = self.run_validation(
            spec_text("AC-001", "AC-002"), {"src/example.test.ts": EXECUTABLE},
            change_design_text=design,
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["follow_up_ac_ids"], ["AC-002"])
        self.assertEqual(result["case_count"], 0)

    def test_skeleton_ac_check_leaves_code_format_to_reviewer(self):
        annotated_test = (
            '/** @ac AC-001 */\n'
            'it.only("[AC-001] 같은 작업을 재시도한다", () => {\n'
            '  expect(retry("job-1")).toBe("job-1");\n'
            '});\n'
        )
        result = self.run_validation(
            spec_text("AC-001"), {"src/example.test.ts": annotated_test},
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["covered_ac_ids"], ["AC-001"])

    def test_passes_playwright_fixme_with_multiple_acs(self):
        test_file = '''import { test } from "@playwright/test";

test.describe("F-002 — 사용자가 결과를 확인한다", () => {
  /**
   * @feature F-002
   * @ac AC-001 AC-002
   * @given 유효한 전제가 있다
   * @when 사용자가 행동한다
   * @then 기대 결과를 확인한다
   */
  test.fixme("[AC-001][AC-002] 전체 흐름을 확인한다", async ({ page }) => {
    // Test Writer가 구체화한다.
  });
});
'''
        result = self.run_validation(
            spec_text("AC-001", "AC-002"),
            {"e2e/F-002.spec.ts": test_file},
            required_runners=["playwright"],
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["covered_ac_ids"], ["AC-001", "AC-002"])

    def test_skeleton_ac_links_do_not_require_behavior_notes(self):
        skeleton = '/** @ac AC-001 */\nit.todo("[AC-001] 기대 결과를 확인한다");\n'
        result = self.run_validation(
            spec_text("AC-001"), {"src/example.test.ts": skeleton},
        )
        self.assertEqual(result["status"], "PASS")

    def test_skeleton_rejects_unknown_ac(self):
        result = self.run_validation(
            spec_text("AC-001"), {"src/example.test.ts": vitest_case("AC-999")},
        )
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["extra_ac_ids"], ["AC-999"])
        self.assertEqual(result["missing_ac_ids"], ["AC-001"])

    def test_change_design_reads_legacy_case_headings(self):
        legacy_heading = "### 변경 " + chr(0x2014) + " "
        design = change_design_text().replace("### 변경: ", legacy_heading)
        result = self.run_validation(
            spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE}, change_design_text=design,
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["cases"][0]["ac_ids"], ["AC-001"])

    def test_change_design_preserves_executable_tests(self):
        result = self.run_validation(
            spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE},
            required_runners=["playwright"], change_design_text=change_design_text(),
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["validation_kind"], "change-design")
        self.assertEqual(result["required_runners"], ["playwright"])
        self.assertIn("runner-coverage", result["semantic_checks_required"])
        self.assertIn("behavior-coverage", result["semantic_checks_required"])
        self.assertNotIn("covered_runners", result)
        self.assertEqual(result["referenced_ac_ids"], ["AC-001"])

    def test_title_alone_does_not_link_ac(self):
        result = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE})
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["missing_ac_ids"], ["AC-001"])

    def test_change_design_digest_binds_spec_design_and_baseline(self):
        def digest(spec=spec_text("AC-001"), plan=change_design_text(), test=EXECUTABLE, runners=None):
            return self.run_validation(spec, {"src/example.test.ts": test},
                                       required_runners=runners, change_design_text=plan)["aggregate_digest"]
        original = digest()
        self.assertNotEqual(original, digest(spec=spec_text("AC-001") + "\n기대 동작 보완\n"))
        self.assertNotEqual(original, digest(plan=change_design_text().replace("조회가 실패했다", "조회가 일시 실패했다")))
        self.assertNotEqual(original, digest(test=EXECUTABLE + "\n// baseline changed\n"))
        self.assertNotEqual(original, digest(runners=["playwright"]))
        self.assertNotEqual(original, digest(plan=change_design_text().replace("- 기준: 현재 테스트", "- 기준: 다른 참고 근거")))

    def test_change_design_digest_is_independent_of_file_argument_order(self):
        files = {"src/example.test.ts": EXECUTABLE, "src/other.test.ts": EXECUTABLE}
        first = self.run_validation(spec_text("AC-001"), files, change_design_text=change_design_text())
        second = self.run_validation(spec_text("AC-001"), dict(reversed(list(files.items()))), change_design_text=change_design_text())
        self.assertEqual(first["aggregate_digest"], second["aggregate_digest"])

    def test_change_design_requires_a_unique_top_level_section(self):
        valid = change_design_text()
        for design in (
            valid.replace("## 테스트 설계", "## 다른 설계"),
            valid.replace("## 테스트 설계", "### 테스트 설계"),
            valid + "\n## 테스트 설계\n",
            valid + "\n### 테스트 설계\n",
            valid.replace("## 테스트 설계", "## 테스트 변경 설계"),
        ):
            with self.subTest(design=design):
                result = self.run_validation(spec_text("AC-001"),
                                             {"src/example.test.ts": EXECUTABLE}, change_design_text=design)
                self.assertEqual(result["status"], "FAIL")
                self.assertIn("invalid-change-section", {item["code"] for item in result["issues"]})

    def test_entire_session_input_is_bound_to_digest(self):
        original = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE},
                                       change_design_text=change_design_text())
        result = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE},
                                     change_design_text=change_design_text().replace(
                                         "- 기준: 현재 테스트", "- 기준: 갱신된 참고 자료"))
        self.assertEqual(result["status"], "PASS")
        self.assertNotEqual(result["aggregate_digest"], original["aggregate_digest"])

    def test_cases_and_ac_links_cannot_leak_from_approval_or_other_sections(self):
        valid = change_design_text()
        # Move the only required mapping out of the design and into approval.
        misplaced_mapping = valid.replace("- AC-001: src/example.test.ts#재시도", "")
        misplaced_mapping = misplaced_mapping.replace(
            "- 기준: 현재 테스트", "- 기준: 현재 테스트\n- AC-001: src/example.test.ts#재시도")
        result = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE},
                                     change_design_text=misplaced_mapping)
        self.assertIn("invalid-ac-links", {item["code"] for item in result["issues"]})
        # A case with an incorrectly promoted heading ends the design section.
        result = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE},
                                     change_design_text=valid.replace("### 변경:", "## 변경:"))
        codes = {item["code"] for item in result["issues"]}
        self.assertIn("invalid-ac-links", codes)

    def test_ac_mapping_ends_at_the_next_case_heading(self):
        extra_case = """### 추가: 다른 행동

- AC: AC-001
- 검증 수준: vitest
- 대상: src/example.test.ts#다른행동
- Given: 다른 조건
- When: 다른 행동
- Then: 다른 결과
- 변경 내용: 추가 검증
- AC-001: 이 행은 case 설명이며 AC 연결 목록이 아니다

"""
        plan = change_design_text().replace("## 참고 근거", extra_case + "## 참고 근거")
        result = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE},
                                     change_design_text=plan)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["case_count"], 2)

    def test_fenced_examples_and_comments_are_not_live_designs(self):
        valid = change_design_text()
        for prefix in (f"```markdown\n{valid}\n```\n", f"~~~markdown\n{valid}\n~~~\n",
                       f"<!--\n{valid}\n-->\n"):
            with self.subTest(prefix=prefix[:15]):
                missing = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE},
                                              change_design_text=prefix)
                self.assertEqual(missing["status"], "FAIL")
                result = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE},
                                             change_design_text=prefix + valid)
                self.assertEqual(result["status"], "PASS")
                self.assertEqual(result["case_count"], 1)
        # Heading-like examples inside the design cannot truncate it or add cases.
        example = "```markdown\n## 참고 근거\n### 변경: 가짜\n- 기능: F-999\n```\n"
        result = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE},
                                     change_design_text=valid.replace("### 변경: 실패 후 재시도한다", example + "### 변경: 실패 후 재시도한다"))
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["case_count"], 1)

    def test_empty_session_input_is_not_a_valid_change(self):
        result = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE},
                                     change_design_text="")
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("invalid-change-section", {issue["code"] for issue in result["issues"]})

    def test_duplicate_mapping_is_rejected(self):
        plan = change_design_text().replace("## 참고 근거",
                                         "### 변경 후 AC 연결\n- AC-001: duplicate\n\n## 참고 근거")
        result = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE},
                                     change_design_text=plan)
        self.assertIn("invalid-ac-links", {item["code"] for item in result["issues"]})

    def test_change_design_leaves_non_ac_fields_to_reviewer(self):
        design = change_design_text().replace("- Then: 같은 작업의 결과를 조회한다", "")
        design = design.replace("- 검증 수준: vitest", "- 검증 수준: browser")
        result = self.run_validation(
            spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE}, change_design_text=design,
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["referenced_ac_ids"], ["AC-001"])

    def test_change_design_rejects_unknown_case_ac(self):
        design = change_design_text().replace("- AC: AC-001", "- AC: AC-999")
        result = self.run_validation(
            spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE}, change_design_text=design,
        )
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("invalid-case-ac", {issue["code"] for issue in result["issues"]})

    def test_change_design_requires_full_ac_reference_map(self):
        result = self.run_validation(spec_text("AC-001", "AC-002"), {"src/example.test.ts": EXECUTABLE},
                                     change_design_text=change_design_text())
        self.assertIn("invalid-ac-links", {issue["code"] for issue in result["issues"]})

    def test_change_design_rejects_duplicate_ac_links_and_sections(self):
        for plan, code in (
            (change_design_text().replace("## 참고 근거", "- AC-001: 중복\n\n## 참고 근거"), "invalid-ac-links"),
            (change_design_text().replace("## 참고 근거", "## 테스트 설계\n\n## 참고 근거"), "invalid-change-section"),
        ):
            with self.subTest(code=code):
                result = self.run_validation(spec_text("AC-001"), {"src/example.test.ts": EXECUTABLE}, change_design_text=plan)
                self.assertIn(code, {issue["code"] for issue in result["issues"]})

    def test_change_design_requires_baseline_files(self):
        result = self.run_validation(spec_text("AC-001"), {}, change_design_text=change_design_text())
        self.assertIn("no-test-files", {issue["code"] for issue in result["issues"]})

    def test_change_design_rejects_unreadable_or_outside_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            root.mkdir()
            (root / "spec.md").write_text(spec_text("AC-001"), encoding="utf-8")
            outside = Path(directory) / "outside.test.ts"
            outside.write_text(EXECUTABLE, encoding="utf-8")
            for file in (outside, Path("missing.test.ts")):
                with self.subTest(file=file):
                    result = MODULE.validate(root=root, spec=Path("spec.md"), feature_id="F-002",
                                             test_files=[file], change_design_text=change_design_text())
                    self.assertIn("invalid-baseline-file", {issue["code"] for issue in result["issues"]})

    def test_change_design_cli_dispatches_without_executing_tests(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "spec.md").write_text(spec_text("AC-001"), encoding="utf-8")
            # Product imports deliberately do not exist: the validator only reads.
            (root / "test.ts").write_text(EXECUTABLE, encoding="utf-8")
            for legacy in (False, True):
                with self.subTest(legacy=legacy):
                    design = change_design_text()
                    args = ["--root", str(root), "--spec", "spec.md",
                            "--change-design-stdin", "--test-file", "test.ts", "--json"]
                    if legacy:
                        args.extend(["--feature-id", "F-002"])
                    else:
                        design = design.replace("- 기능: F-002", "- Spec: spec.md")
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output), patch.object(MODULE.sys, "stdin", io.StringIO(design)):
                        code = MODULE.main(args)
                    result = json.loads(output.getvalue())
                    self.assertEqual(code, 0)
                    self.assertEqual(result["validation_kind"], "change-design")
                    self.assertEqual(result["test_files"], ["test.ts"])
                    self.assertEqual(result["change_source"], "stdin")
            self.assertEqual(sorted(path.name for path in root.iterdir()), ["spec.md", "test.ts"])


    def test_legacy_change_design_file_argument_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            MODULE.main(["--root", ".", "--spec", "spec.md", "--feature-id", "F-002",
                         "--change-design", "obsolete.md"])
        self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
