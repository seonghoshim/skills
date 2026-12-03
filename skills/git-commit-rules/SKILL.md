---
name: git-commit-rules
description: Conventional Commits 형식으로 커밋 메시지를 작성하거나 검토한다. 연결된 이슈가 있으면 제목 끝에 번호를 적고, AI 파이프라인 커밋에는 검증된 Session을 기록한다. 승인된 파이프라인의 커밋 메시지 작성 단계에도 사용한다.
license: Apache-2.0
---

# git-commit-rules

Conventional Commits 형식으로 변경의 목적을 짧게 작성한다. 선택된 diff에서 변경의 목적을 확인한다. 독립적으로 검토할 수 있는 변경이 섞여 있으면 호출자에게 커밋 분할을 제안한다.

## 제목

- `<type>(<scope>): <변경 요약> (#이슈번호)` 형식을 사용한다. scope는 필요할 때만 쓰고, 이슈 번호는 실제로 연결된 경우에만 제목 끝에 넣는다.
- type은 `feat`, `fix`, `refactor`, `perf`, `docs`, `test`, `chore`, `build`, `ci`, `style`, `revert` 중에서 선택한다.
- 언어와 대소문자 표기는 저장소 관례를 따른다. 관례가 없으면 제목의 변경 요약과 본문을 한국어로 작성한다. `type`, `scope`와 코드 식별자는 원문을 유지한다.
- 이슈 번호를 포함해 50자 이내를 권장하고, 최대 72자로 제한한다. 제목 끝에는 마침표를 붙이지 않는다.
- 호환성을 깨는 변경은 type 또는 scope 뒤에 `!`를 붙이거나 `BREAKING CHANGE:` 후행 필드로 표시한다.

## 본문과 이슈 참조

- 제목으로 목적을 충분히 설명할 수 있으면 본문을 생략한다. 호환성 변경, 보안 수정, 데이터 마이그레이션, 기존 커밋 되돌리기는 이유, 영향 또는 필요한 조치를 기록한다.
- 설명은 72자를 기준으로 줄을 나누고 목록에는 `-`를 쓴다. 경로와 ID는 줄을 나누거나 축약하지 않는다.
- 제목의 `(#42)`는 이슈 참조다. 해당 이슈를 닫기로 한 경우에만 별도 줄에 `Closes #42`를 쓴다. 추가 참조는 확인된 이슈만 `Refs #17`처럼 표시한다.
- 도입 문구, diff에서 바로 확인할 수 있는 변경의 반복, scope와 겹치는 파일명, 불필요한 이모지나 도구 홍보 문구를 줄인다. 작성자 표기는 저장소에서 요구하는 방식을 따르며 확인되지 않은 `Co-Authored-By`를 추가하지 않는다.

## Session 추적

AI 파이프라인은 변경 작성과 커밋을 같은 AI 세션에서 진행한다. 커밋 메시지의 본문을 생략하더라도 해당 세션의 `Session: claude:<id>` 또는 `Session: codex:<id>`를 한 줄 기록한다. ID는 줄 길이 제한과 관계없이 온전히 기록하며, 같은 값이 이미 있으면 중복해서 넣지 않는다.

커밋의 판단 근거는 보존된 세션에서 사용자 결정, 참조 자료, 실제 검사 결과와 당시 설명으로 추적한다. 기록을 조회할 수 없으면 확인 가능한 범위를 밝힌다. 세션 원문이나 인증 정보는 Git에 넣지 않는다.

### 런타임 검증과 커밋

공통 도구는 `skills/git-commit-rules/scripts/session-stamp.mjs`다.

- Claude의 `SessionStart` 훅은 이벤트의 `session_id`를 `CLAUDE_ENV_FILE`의 `AI_SESSION_TOOL`과 `AI_SESSION_ID`로 전달한다.
- Codex의 시작 훅은 이벤트의 `session_id`를 검증하고, 세션 환경변수가 있으면 이벤트와 값이 일치하는지 확인한다. 커밋 시에는 도구 실행 환경의 `CODEX_THREAD_ID`를 사용한다.
- 부모는 승인된 파일을 스테이징하고 메시지 파일을 준비한 뒤 아래 명령을 실행한다. 스크립트는 런타임 세션을 삽입 및 검증하고 `git commit -F`로 커밋한 뒤 저장된 메시지를 확인한다.
- 런타임 ID가 없거나 값이 충돌하거나 메시지의 `Session` 형식이 잘못되면 커밋이 차단된다. 메시지 파일에 적은 ID는 런타임 검증을 대신할 수 없다.

```bash
node "<플러그인 설치 루트>/skills/git-commit-rules/scripts/session-stamp.mjs" commit <message-file>
```

## 예시

```text
feat(search): 저장한 검색 조건 다시 열기 (#42)

검색 조건을 자주 바꾸는 사용자가 이전 설정을 다시 입력하는 일을 줄인다.

Session: codex:<verified-session-id>
```

```text
feat(api)!: 주문 API 경로 변경 (#43)

BREAKING CHANGE: 호출자는 /v1/orders 대신 /v1/checkout을 사용한다.
Session: claude:<verified-session-id>
```

## 반환

작성하거나 검토한 커밋 메시지를 코드 블록으로 반환한다. 이슈나 세션의 출처를 확인하지 못했거나 변경을 분할할 필요가 있으면 메시지 밖에 짧게 적는다. 파일 스테이징, 커밋, 수정, 푸시와 Spec 또는 카탈로그 상태 갱신은 호출자가 담당한다.
