# 이 저장소를 고칠 때

이 저장소 루트는 Claude Code 플러그인 `seongho`의 루트다. `.claude-plugin/plugin.json`은 플러그인 매니페스트이고, `.claude-plugin/marketplace.json`은 마켓플레이스 `seongho-skills`의 목록이다. `skills/<이름>/SKILL.md`와 `agents/<이름>.md`는 자동으로 인식된다.

- 마켓플레이스의 `seongho` 소스는 레포 루트(`./`)다.
- `diagram-design`은 업스트림을 HTTPS `url`로 참조한다. SSH 키가 없는 사용자도 설치할 수 있어야 한다.
- 이 문서는 저장소 유지보수 세션에서 사용한다. 제품 프로젝트의 지식은 대상 프로젝트 지침과 코드에서 읽는다.

## 불변 규칙

- 스킬 간 호출은 Skill 도구의 `seongho:<이름>`을 사용한다. 사용자에게는 `/seongho:dev-pipeline`처럼 안내한다. 수동 진입점에는 `disable-model-invocation: true`를 유지하고, 하위 스킬은 호출 가능해야 한다.
- 스택, 실행 명령, 프로젝트 규칙은 대상의 `CLAUDE.md`, `AGENTS.md`, `README`와 현재 설정에서 확인한다. 독립 실행자에는 승인된 Plan의 명령, 작업 디렉터리, 환경을 전달한다.
- Spec은 `AC-001` 형식의 완료 조건을 사용한다. 형식을 바꾸면 Spec 템플릿, `test-design`의 검사기와 리뷰 기준, Plan과 검증의 연결 규칙을 함께 확인한다.
- Plan은 Phase별 Task와 인계 결과를 기록한다. 역할에 전달할 작업 지시는 위임할 때 조립한다. 진행 상태, 수정 횟수와 실행 결과는 [세션 인계 규칙](skills/dev-pipeline/references/execution-record.md)에 따른다.
- Test Design의 검사와 독립 리뷰, 현재 설계에 대한 사용자 승인을 확인한 뒤 개발한다. Spec과 Plan 승인은 Test Design 승인을 대체하지 않는다.
- 제품 코드 및 테스트 작성과 독립 검증을 분리한다. 검증자 배정이나 책임이 바뀌면 파이프라인 7단계, 해당 에이전트와 README를 함께 갱신한다.
- 파이프라인 단계를 바꾸면 `skills/dev-pipeline/SKILL.md`, 하위 스킬과 참조 문서, README에서 단계 번호를 확인한다.
- 파이프라인 커밋에는 `session-stamp.mjs`를 사용한다. Session 형식이나 훅 연동을 바꾸면 `git-commit-rules`, `hooks/hooks.json`, 파이프라인 9단계를 함께 갱신한다. 푸시와 MR 제출은 요청 범위를 따른다.
- 플러그인 에이전트가 참조하는 `skills/...` 경로는 설치 루트에서 해석한다. 스킬이나 에이전트를 추가하거나 제거하면 README의 구성도 맞춘다.

## 릴리스

- 설치본 갱신이 필요하면 `.claude-plugin/plugin.json`의 `version`을 올린다.
- 커밋 전 `scripts/validate.sh`를 실행한다.
- 설치 시험은 임시 `CLAUDE_CONFIG_DIR`에서 현재 저장소를 마켓플레이스로 추가하고 `seongho@seongho-skills`를 설치해 확인한다.
