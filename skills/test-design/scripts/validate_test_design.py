#!/usr/bin/env python3
"""Check AC links in test skeletons and session-provided test changes."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


SPEC_AC = re.compile(r"\*\*(AC-\d{3}):\*\*")
AC_ID = re.compile(r"\bAC-\d{3}\b")
CASE = re.compile(
    r"/\*\*(?P<doc>(?:(?!\*/).)*)\*/\s*"
    r"(?P<call>(?:it|test)(?:\.\w+)?)\s*\(\s*"
    r"(?P<quote>[\"'])(?P<title>.*?)(?P=quote)",
    re.DOTALL,
)


def relative_label(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def parse_spec_acs(text: str) -> list[str]:
    return SPEC_AC.findall(text)


def markdown_structure(text: str) -> str:
    """Mask comments and fenced examples without changing source offsets."""
    text = re.sub(r"<!--.*?(?:-->|\Z)",
                  lambda match: re.sub(r"[^\n]", " ", match.group()), text,
                  flags=re.DOTALL)
    lines: list[str] = []
    fence = ""
    for line in text.splitlines(keepends=True):
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence:
            if re.fullmatch(r" {0,3}" + re.escape(fence[0]) +
                            "{" + str(len(fence)) + r",}[ \t]*\n?", line):
                fence = ""
            lines.append(re.sub(r"[^\n]", " ", line))
        elif marker:
            fence = marker.group(1)
            lines.append(re.sub(r"[^\n]", " ", line))
        else:
            lines.append(line)
    return "".join(lines)


def markdown_sections(text: str, level: int, title: str) -> list[tuple[int, int]]:
    """Body spans of exact headings, ending at a sibling or ancestor heading."""
    headings = list(re.finditer(r"^(#{1,6})[ \t]+([^\n]+?)[ \t]*$",
                                markdown_structure(text), re.MULTILINE))
    spans = []
    for index, heading in enumerate(headings):
        if len(heading.group(1)) != level or heading.group(2) != title:
            continue
        start = heading.end()
        if text[start:start + 1] == "\n":
            start += 1
        end = next((later.start() for later in headings[index + 1:]
                    if len(later.group(1)) <= level), len(text))
        spans.append((start, end))
    return spans


def parse_follow_up_acs(text: str, spec_acs: set[str]) -> tuple[set[str], list[dict[str, str]]]:
    entries = [line.rstrip() for line in markdown_structure(text).splitlines() if line.strip()]
    ids: set[str] = set()
    issues: list[dict[str, str]] = []
    for line in entries:
        match = re.fullmatch(r"- (AC-\d{3}):[ \t]*(\S.*)", line)
        if match is None or match[1] not in spec_acs or match[1] in ids:
            issues.append({"code": "invalid-follow-up-ac",
                           "message": f"후속 Test 인계에 현재 Spec AC와 검증 내용을 중복 없이 기록해야 합니다: {line}"})
            continue
        ids.add(match[1])
    if not entries:
        issues.append({"code": "empty-follow-up", "message": "후속 Test 인계 내용이 필요합니다."})
    return ids, issues


def validate_session_design(
    *, root: Path, spec: Path, feature_id: str | None, test_files: list[Path],
    session_text: str, required_runners: list[str] | None = None,
    skeleton: bool = False,
) -> dict[str, object]:
    """Check design references and bind evidence; semantic coverage needs review."""
    issues: list[dict[str, object]] = []
    inputs: dict[str, str] = {}

    def issue(code: str, message: str) -> None:
        issues.append({"code": code, "message": message})

    try:
        root = root.resolve(strict=True)
        spec_path = spec if spec.is_absolute() else root / spec
        spec_text = spec_path.resolve(strict=True).read_text(encoding="utf-8")
    except (OSError, UnicodeError, ValueError) as error:
        return {"status": "ERROR", "feature_id": feature_id, "issues": [],
                "message": f"Spec을 읽을 수 없습니다: {error}"}

    spec_acs = parse_spec_acs(spec_text)
    spec_ac_set = set(spec_acs)
    if not spec_acs or len(spec_acs) != len(spec_ac_set):
        issue("invalid-spec-acs", "Spec AC 정의가 없거나 중복됐습니다.")
    if feature_id is not None and feature_id not in spec_text:
        issue("spec-feature-mismatch", "Spec의 Feature ID가 일치하지 않습니다.")

    designs = markdown_sections(session_text, 2, "테스트 설계")
    nested_designs = markdown_sections(session_text, 3, "테스트 설계")
    valid_location = len(designs) == 1 and not nested_designs
    section = session_text[slice(*designs[0])] if valid_location else ""
    if not valid_location:
        issue("invalid-change-section",
              "세션에서 전달한 변경 내용에 '## 테스트 설계'가 정확히 하나 필요합니다. "
              "설계 원문은 세션에서 전달해야 합니다.")
    design_text = markdown_structure(section)
    follow_up = markdown_sections(design_text, 3, "후속 Test 인계")
    follow_up_acs: set[str] = set()
    if len(follow_up) == 1:
        follow_up_acs, follow_up_issues = parse_follow_up_acs(
            design_text[slice(*follow_up[0])], spec_ac_set,
        )
        issues.extend(follow_up_issues)
    elif follow_up:
        issue("duplicate-follow-up", "'### 후속 Test 인계'는 한 번만 작성합니다.")

    def fields(text: str) -> dict[str, str]:
        return dict(re.findall(r"^- ([^:\n]+):[ \t]*(.*)$", text, re.MULTILINE))

    header = fields(re.split(r"^#{1,6}[ \t]+", design_text, maxsplit=1,
                             flags=re.MULTILINE)[0])
    spec_label = relative_label(spec_path, root)
    if feature_id is None and header.get("Spec") != spec_label:
        issue("design-spec-mismatch", "세션 설계의 Spec 경로가 검사 대상과 일치해야 합니다.")
    if feature_id is not None and header.get("기능") != feature_id:
        issue("design-feature-mismatch", "변경 설계의 기능 ID가 일치하지 않습니다.")
    cases: list[dict[str, object]] = []
    skeleton_acs: set[str] = set()
    skeleton_targets: list[tuple[str, str]] = []
    for match in re.finditer(
        r"^### (추가|변경|제거)(?::[ \t]+|[ \t]+\u2014[ \t]+)([^\n]+)\n(.*?)(?=^#{1,3}[ \t]+|\Z)",
        design_text, re.MULTILINE | re.DOTALL,
    ):
        action, title, body = match.groups()
        values = fields(body)
        acs = set(AC_ID.findall(values.get("AC", "")))
        if not acs or acs - spec_ac_set:
            issue("invalid-case-ac", f"{title}: 현재 Spec의 AC를 연결해야 합니다.")
        case: dict[str, object] = {"action": action, "title": title, "ac_ids": sorted(acs)}
        if skeleton:
            if action != "추가":
                issue("invalid-skeleton-action", f"{title}: 초기 골격 케이스는 추가로 기록해야 합니다.")
            target = values.get("대상", "")
            file, separator, selector = target.partition("#")
            if not separator or not file.strip() or not selector.strip():
                issue("invalid-skeleton-target", f"{title}: 골격 파일 경로와 케이스를 지정해야 합니다.")
            else:
                skeleton_targets.append((title, file.strip()))
                skeleton_acs.update(acs & spec_ac_set)
            case["target"] = target
        cases.append(case)

    if skeleton:
        referenced = skeleton_acs | follow_up_acs
        missing = sorted(spec_ac_set - referenced)
        if missing:
            issue("missing-ac-coverage", "골격과 후속 Test 인계에서 누락된 AC: " + ", ".join(missing))
    else:
        mapping = markdown_sections(design_text, 3, "변경 후 AC 연결")
        references = re.findall(
            r"^- (AC-\d{3}):[ \t]*(.*)$", design_text[slice(*mapping[0])], re.MULTILINE,
        ) if len(mapping) == 1 else []
        referenced = {ac for ac, target in references if target.strip()}
        if referenced != spec_ac_set or len(references) != len(referenced):
            issue("invalid-ac-links", "변경 후 AC 연결에 현재 Spec의 모든 AC와 case 또는 후속 인계 위치를 중복 없이 기록해야 합니다.")

    if not skeleton and not test_files:
        issue("no-test-files", "변경 설계 검토에 사용할 기존 테스트 파일이 필요합니다.")
    for raw in test_files:
        path = raw if raw.is_absolute() else root / raw
        try:
            path = path.resolve(strict=True)
            path.relative_to(root)
            label = relative_label(path, root)
            if label in inputs:
                issue("duplicate-test-file", f"중복 테스트 파일: {label}")
            inputs[label] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError, ValueError) as error:
            issue("invalid-baseline-file", f"기존 테스트를 읽을 수 없습니다: {error}")

    baseline_files = sorted(inputs)
    for title, file in skeleton_targets:
        if file not in inputs:
            issue("unbound-skeleton-file", f"{title}: 대상 경로가 검사한 골격 파일에 없습니다: {file}")
    inputs["spec:" + spec_label] = spec_text
    kind = "skeleton-design" if skeleton else "change-design"
    inputs["session:" + kind] = session_text
    digest = hashlib.sha256()
    digest.update(json.dumps({"feature_id": feature_id, "required_runners": sorted(set(required_runners or []))}, sort_keys=True).encode("utf-8") + b"\0")
    for label, text in sorted(inputs.items()):
        digest.update(label.encode("utf-8") + b"\0" + text.encode("utf-8") + b"\0")
    return {
        "status": "FAIL" if issues else "PASS", "validation_kind": kind,
        "feature_id": feature_id, "spec": relative_label(spec_path, root),
        "change_source": "stdin", "test_files": baseline_files,
        "spec_ac_ids": sorted(spec_ac_set), "referenced_ac_ids": sorted(referenced),
        "follow_up_ac_ids": sorted(follow_up_acs),
        "required_runners": sorted(set(required_runners or [])),
        "semantic_checks_required": [
            "behavior-coverage", "runner-coverage",
            "skeleton-case-binding" if skeleton else "baseline-preservation",
        ],
        "case_count": len(cases), "cases": cases,
        "aggregate_digest": "sha256:" + digest.hexdigest(), "issues": issues,
    }


def validate_file(
    path: Path,
    *,
    root: Path,
    feature_id: str | None,
) -> tuple[list[dict[str, object]], list[dict[str, object]], set[str], str]:
    issues: list[dict[str, object]] = []
    cases: list[dict[str, object]] = []
    covered: set[str] = set()
    label = relative_label(path, root)

    def issue(code: str, message: str, case_title: str | None = None) -> None:
        item: dict[str, object] = {"code": code, "file": label, "message": message}
        if case_title is not None:
            item["case"] = case_title
        issues.append(item)

    try:
        resolved = path.resolve(strict=True)
        resolved.relative_to(root.resolve(strict=True))
        text = resolved.read_text(encoding="utf-8")
    except ValueError:
        issue("outside-target-root", "테스트 골격 파일은 targetRoot 안에 있어야 합니다.")
        return issues, cases, covered, ""
    except (OSError, UnicodeError) as error:
        issue("unreadable-test-file", str(error))
        return issues, cases, covered, ""

    for match in CASE.finditer(text):
        doc = match.group("doc")
        title = match.group("title")
        call = match.group("call")
        doc_feature = re.findall(r"@feature\s+([A-Za-z0-9_.:-]+)", doc)
        doc_acs = set(AC_ID.findall(" ".join(re.findall(r"@ac\s+([^\n*]+)", doc))))
        title_acs = set(AC_ID.findall(title))

        if feature_id is not None and doc_feature and doc_feature != [feature_id]:
            issue("invalid-case-feature", f"케이스의 AC가 대상 기능 {feature_id}에 속해야 합니다.", title)
        if not doc_acs:
            issue("missing-case-ac", "case doc에 하나 이상의 @ac가 필요합니다.", title)
        if doc_acs != title_acs:
            issue("case-ac-mismatch", "case doc의 @ac와 제목의 AC ID가 일치해야 합니다.", title)

        covered.update(doc_acs)
        cases.append(
            {
                "file": label,
                "call": call,
                "title": title,
                "ac_ids": sorted(doc_acs),
            }
        )

    return issues, cases, covered, text


def validate(
    *,
    root: Path,
    spec: Path,
    test_files: list[Path],
    feature_id: str | None = None,
    required_runners: list[str] | None = None,
    change_design_text: str | None = None,
    follow_up_text: str | None = None,
    skeleton_design_text: str | None = None,
) -> dict[str, object]:
    if skeleton_design_text is not None:
        return validate_session_design(
            root=root, spec=spec, feature_id=None, test_files=test_files,
            required_runners=required_runners, session_text=skeleton_design_text, skeleton=True,
        )
    if change_design_text is not None:
        return validate_session_design(
            root=root, spec=spec, feature_id=feature_id, test_files=test_files,
            required_runners=required_runners, session_text=change_design_text,
        )
    issues: list[dict[str, object]] = []
    cases: list[dict[str, object]] = []
    covered: set[str] = set()
    digest = hashlib.sha256()

    try:
        root = root.resolve(strict=True)
        spec_path = spec if spec.is_absolute() else root / spec
        spec_text = spec_path.resolve(strict=True).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        return {
            "status": "ERROR",
            "feature_id": feature_id,
            "issues": [],
            "message": f"Spec을 읽을 수 없습니다: {error}",
        }

    spec_acs = parse_spec_acs(spec_text)
    if not spec_acs:
        issues.append({"code": "no-spec-ac", "file": relative_label(spec_path, root), "message": "Spec에서 AC-### 정의를 찾지 못했습니다."})
    if len(spec_acs) != len(set(spec_acs)):
        issues.append({"code": "duplicate-spec-ac", "file": relative_label(spec_path, root), "message": "Spec AC ID가 중복됐습니다."})
    if feature_id is not None and feature_id not in spec_text:
        issues.append({"code": "spec-feature-mismatch", "file": relative_label(spec_path, root), "message": f"Spec에서 Feature ID {feature_id}를 찾지 못했습니다."})

    spec_ac_set = set(spec_acs)
    if feature_id is None:
        digest.update(b"spec:\0" + relative_label(spec_path, root).encode("utf-8") + b"\0")
        digest.update(spec_text.encode("utf-8") + b"\0")
        digest.update(json.dumps(sorted(set(required_runners or []))).encode("utf-8") + b"\0")
    follow_up_acs: set[str] = set()
    if follow_up_text is not None:
        follow_up_acs, follow_up_issues = parse_follow_up_acs(follow_up_text, spec_ac_set)
        issues.extend(follow_up_issues)
        digest.update(b"session:follow-up\0" + follow_up_text.encode("utf-8") + b"\0")
        if feature_id is not None:
            digest.update(spec_text.encode("utf-8") + b"\0")
            digest.update(json.dumps(sorted(set(required_runners or []))).encode("utf-8") + b"\0")

    normalized_files: list[Path] = []
    for raw_path in test_files:
        path = raw_path if raw_path.is_absolute() else root / raw_path
        normalized_files.append(path)
        file_issues, file_cases, file_covered, text = validate_file(
            path, root=root, feature_id=feature_id
        )
        issues.extend(file_issues)
        cases.extend(file_cases)
        covered.update(file_covered)
        if text:
            label = relative_label(path, root)
            digest.update(label.encode("utf-8"))
            digest.update(b"\0")
            digest.update(text.encode("utf-8"))
            digest.update(b"\0")

    missing = sorted(spec_ac_set - covered - follow_up_acs)
    extra = sorted(covered - spec_ac_set)
    if missing:
        issues.append({"code": "missing-ac-coverage", "file": "", "message": "골격과 후속 Test 인계에서 누락된 AC: " + ", ".join(missing)})
    if extra:
        issues.append({"code": "unknown-ac-reference", "file": "", "message": "Spec에 없는 AC 참조: " + ", ".join(extra)})

    return {
        "status": "FAIL" if issues else "PASS",
        "validation_kind": "skeleton",
        "feature_id": feature_id,
        "spec": relative_label(spec_path, root),
        "test_files": [relative_label(path, root) for path in normalized_files],
        "spec_ac_ids": sorted(spec_ac_set),
        "covered_ac_ids": sorted(covered),
        "follow_up_ac_ids": sorted(follow_up_acs),
        "missing_ac_ids": missing,
        "extra_ac_ids": extra,
        "case_count": len(cases),
        "cases": cases,
        "aggregate_digest": "sha256:" + digest.hexdigest(),
        "issues": issues,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", required=True, type=Path, help="대상 프로젝트 루트")
    parser.add_argument("--spec", required=True, type=Path, help="targetRoot 기준 Spec 경로 또는 절대 경로")
    parser.add_argument("--feature-id", help="Feature ID를 사용한 이전 검사 기록 재현")
    parser.add_argument("--test-file", action="append", default=[], type=Path, help="targetRoot 기준 골격 또는 기존 테스트 파일; 반복 가능")
    stdin_mode = parser.add_mutually_exclusive_group()
    stdin_mode.add_argument("--skeleton-design-stdin", action="store_true", help="초기 골격의 AC 연결 및 후속 인계를 세션에서 전달")
    stdin_mode.add_argument("--change-design-stdin", action="store_true", help="변경 내용을 세션에서 표준입력으로 전달; 별도 설계 파일을 읽거나 쓰지 않음")
    stdin_mode.add_argument("--follow-up-stdin", action="store_true", help="초기 설계의 후속 Test 인계를 세션에서 표준입력으로 전달")
    parser.add_argument("--require-runner", action="append", default=[], help="승인 Plan의 필수 러너 이름. 검증 배정은 리뷰에서 확인")
    parser.add_argument("--json", action="store_true", help="JSON 결과 출력")
    args = parser.parse_args(argv)
    if args.skeleton_design_stdin and args.feature_id is not None:
        parser.error("--feature-id는 이전 검사 기록 재현에만 사용할 수 있습니다.")

    try:
        skeleton_design_text = sys.stdin.read() if args.skeleton_design_stdin else None
        change_design_text = sys.stdin.read() if args.change_design_stdin else None
        follow_up_text = sys.stdin.read() if args.follow_up_stdin else None
    except (OSError, UnicodeError) as error:
        parser.error(f"세션 인계 표준입력을 읽을 수 없습니다: {error}")

    result = validate(
        root=args.root,
        spec=args.spec,
        feature_id=args.feature_id,
        test_files=args.test_file,
        required_runners=args.require_runner,
        change_design_text=change_design_text,
        follow_up_text=follow_up_text,
        skeleton_design_text=skeleton_design_text,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        target = args.feature_id or result.get("spec", args.spec)
        print(f"{result['status']}: {target} ({result.get('case_count', 0)} cases)")
        for item in result.get("issues", []):
            print(f"- {item['code']}: {item['message']}")
        if result.get("message"):
            print(result["message"])

    return 0 if result["status"] == "PASS" else 2 if result["status"] == "ERROR" else 1


if __name__ == "__main__":
    sys.exit(main())
