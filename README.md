# seongho-skills

Claude Code에서 신규 기능을 개발하는 플러그인입니다. `kickoff`로 새 프로젝트를 정리하고, `dev-pipeline`으로 인터뷰부터 명세, 계획, 테스트 설계, 구현과 독립 검증을 진행합니다.

## 구성

- 저장소 루트가 `seongho` 플러그인입니다. `skills/`는 작업 절차, `agents/`는 Claude Code 전용 역할, `hooks/`는 커밋 세션 추적을 제공합니다.
- 개발 스킬과 Claude 에이전트는 GitLab `ai-sdlc/4-implementation`의 `feat/implementation-plugin` 커밋 `3d5fa2f`를 기준으로 가져왔습니다. 이 구성은 `seongho:` 호출, 프로젝트별 검사 명령과 요청받은 Git 제출 범위를 사용합니다.
- `diagram-design`은 같은 마켓플레이스에서 제공하는 [별도 업스트림 플러그인](https://github.com/cathrynlavery/diagram-design)입니다.

| 스킬 | 역할 |
|---|---|
| `kickoff` | 제품 인터뷰로 mission, roadmap과 tech-stack을 확정하고 `docs/product/`에 저장한다. |
| `dev-pipeline` | 기능 개발 10단계를 연결하고 승인과 재개를 조율한다. |
| `interview` | 확인된 사실을 바탕으로 제품 동작과 범위를 사용자와 확정한다. |
| `spec` | 인터뷰 결산을 `AC-001` 형식의 완료 조건으로 정리하고 독립 리뷰와 사용자 승인으로 확정한다. |
| `plan` | 승인된 Spec을 바탕으로 변경 대상, 구현 방법, 검증 방법과 Phase별 작업 순서를 정한다. |
| `test-design` | 테스트 골격이나 변경 설계의 AC 연결을 검사하고 독립 리뷰와 사용자 승인을 받는다. |
| `develop` | 제품 코드 작성과 테스트 구체화, 자체 검사와 독립 검증 인계를 조율한다. |
| `spec-check` | 승인된 Spec에 코드와 assertion을 읽기 전용으로 대조한다. |
| `pr-create` | 요청을 받아 푸시된 변경으로 GitHub PR을 생성하거나 기존 PR을 재사용하고, 이어서 `pr-review`로 리뷰를 게시한다. |
| `pr-review` | GitHub PR을 독립 리뷰한다. 단독 호출의 코멘트 게시는 사용자 승인 범위를 따른다. |
| `postmortem` | 당시 기준과 Session 기록으로 원인과 놓친 단계를 찾아 개선안을 저장한다. |
| `git-commit-rules` | 커밋 메시지 작성과 검토에 사용하며 파이프라인의 Session 기록 방식을 설명한다. |

`frontend-dev`, `backend-dev`, `test-writer`가 작성 역할을 맡습니다. `spec-reviewer`, `test-design-reviewer`, `pr-reviewer`는 독립 리뷰를 맡습니다. 프론트엔드 독립 실행은 `test-web`과 Playwright 기반 `e2e-web`을 사용하고, 다른 러너는 프로젝트의 독립 실행자에 배정합니다.

## 설치

Claude Code에서 실행합니다.

```text
/plugin marketplace add seonghoshim/skills
/plugin install seongho@seongho-skills
```

별도 다이어그램 플러그인을 설치하려면 `/plugin install diagram-design@seongho-skills`를 실행합니다. 로컬 복사본은 저장소 루트에서 `claude --plugin-dir .`로 확인할 수 있습니다.

## 사용

새 프로젝트의 제품 문서를 정리하려면 다음 명령을 실행합니다.

```text
/seongho:kickoff <만들고 싶은 제품 한 줄>
```

신규 기능은 제품 저장소에서 시작합니다.

```text
/seongho:dev-pipeline <구현하려는 기능이나 변경 요청>
```

확정 Spec에서 시작하거나 Plan까지만 요청할 수 있습니다. Spec의 완료 조건과 구현 단계를 연결하고, 승인 버전, 검사 결과, 수정 횟수와 다음 행동은 세션 인계에 남깁니다. 기존 개인판 형식으로 진행 중인 기능은 해당 파이프라인 버전에서 마무리하고, 새 파이프라인은 신규 기능부터 적용합니다.

## 프로젝트가 준비할 것

- 프로젝트 지침이나 README에 빌드, 린트, 타입 검사, 테스트와 E2E의 공식 명령 및 실행 디렉터리를 둡니다. 승인할 Plan에 해당 작업에 필요한 명령, 환경과 Mock 및 실제 연동 범위를 기록합니다.
- Test Design의 연결 검사에는 Python 3, 파이프라인 커밋의 `SessionStart` 훅에는 Node.js가 필요합니다. PR 생성과 리뷰에는 인증된 GitHub CLI `gh`가 필요합니다.
- 최종 승인 후 Session이 붙은 커밋을 만들며, 푸시와 PR은 요청 범위에 맞춰 진행합니다.

[저장소 유지보수 지침](CLAUDE.md)을 따릅니다. 릴리스 전에는 `scripts/validate.sh`로 마켓플레이스, 매니페스트, 스킬과 에이전트를 검증합니다.
