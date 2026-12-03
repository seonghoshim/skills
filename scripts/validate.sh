#!/usr/bin/env bash
# 플러그인 구성을 한 번에 검증한다. 사용법: scripts/validate.sh [저장소 경로]
set -euo pipefail

ROOT="$(cd "${1:-$(dirname "$0")/..}" && pwd -P)"
fail=0

run() { # run <설명> <명령...>
  local label="$1"; shift
  if out="$("$@" 2>&1)"; then echo "통과: $label"; else echo "실패: $label"; echo "$out" | sed 's/^/    /'; fail=1; fi
}

validate_root() {
  local report status=0
  report="$(claude plugin validate "$1" --strict --json)" || status=$?
  if [ "$status" -eq 0 ]; then
    return 0
  fi

  # 루트 CLAUDE.md는 이 저장소의 유지보수 지침이다. 플러그인과 함께 로드되지 않는다는 안내만 허용한다.
  if [ "$status" -eq 1 ] && node -e '
    const fs = require("node:fs");
    const validation = JSON.parse(fs.readFileSync(0, "utf8"));
    const reports = [validation.manifest, ...validation.contents];
    const errors = reports.flatMap(report => report.errors);
    const warnings = reports.flatMap(report => report.warnings.map(warning => ({file: report.file, ...warning})));
    const [warning] = warnings;
    const expectedMessage = "CLAUDE.md at the plugin root is not loaded as project context.";
    const matches = errors.length === 0 && warnings.length === 1
      && warning.file === process.argv[1] && warning.path === "root"
      && warning.message.startsWith(expectedMessage);
    process.exit(matches ? 0 : 1);
  ' "$ROOT/CLAUDE.md" <<<"$report"; then
    return 0
  fi

  echo "$report"
  return "$status"
}

run "마켓플레이스 (marketplace.json)" validate_root "$ROOT"
run "플러그인 매니페스트 (.claude-plugin/plugin.json)" validate_root "$ROOT/.claude-plugin/plugin.json"
run "스킬 (skills)" claude plugin validate "$ROOT/skills" --strict
run "에이전트 (agents)" claude plugin validate "$ROOT/agents" --strict

exit $fail
