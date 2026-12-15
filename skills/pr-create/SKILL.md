---
name: pr-create
description: Push된 변경으로 GitHub PR을 생성하거나 동일 head, base의 열린 PR을 재사용하고, 이어서 seongho:pr-review로 독립 리뷰를 게시한다. PR 생성 요청이나 승인된 파이프라인의 PR 생성 단계에서 사용하며 코드 작성, 커밋, 승인, 병합은 수행하지 않는다.
---

# pr-create

변경 목적과 실제 검증 결과를 설명하는 PR을 생성하고, 같은 흐름에서 독립 리뷰를 게시한다. GitHub 호출은 `gh`를 사용한다.

## 입력과 대상 확인

입력은 `[base 브랜치] [--draft] [--no-review]`다.

- 사용자 요청과 현재 Git remote에서 base 저장소(`OWNER/REPO`, GitHub Enterprise는 `HOST/OWNER/REPO`), head 저장소와 head 브랜치를 확인한다. fork에서 올리는 PR은 head를 `<owner>:<branch>`로 지정한다. 제품 자료는 확인된 `targetRoot` 기준으로 읽으며 Git repo root와 같다고 가정하지 않는다.
- base 브랜치는 명시된 입력, 같은 작업의 승인 기록을 재사용한다. 없거나 충돌할 때만 사용자에게 확인하며 기본 브랜치를 추측하지 않는다.
- head와 base가 다르고 원격에 존재하는지, head의 Push된 SHA가 생성하려는 코드 기준과 일치하는지 확인한다. 미커밋 변경은 PR에 포함되지 않음을 알리고 자동 커밋하지 않는다. Push가 필요하면 승인된 커밋, Push 단계로 반환한다.
- `gh auth status`로 대상 host의 인증을 확인한다. 토큰은 출력하지 않는다.
- PR 생성 요청 또는 생성까지 포함한 파이프라인 승인 근거가 있어야 외부 생성을 수행한다. 제목, 본문 작성만 요청한 경우 초안만 반환하고 리뷰도 게시하지 않는다.

## 기존 PR과 변경 분석

같은 base 저장소, head 저장소와 브랜치, base 브랜치의 **열린 PR**을 먼저 조회한다. 하나면 기존 URL, Draft 여부를 반환하며 제목과 본문을 덮어쓰지 않는다. 둘 이상이면 대상을 식별할 정보를 반환한다. 닫히거나 병합된 PR은 자동 재개하지 않는다.

원격 refs를 갱신하고 head, base SHA를 고정한다. `git diff <base-sha>...<head-sha>`로 변경을, `git log <base-sha>..<head-sha>`로 head 쪽 커밋을 확인한다. 비어 있는 diff로 PR을 만들지 않는다. 전체 변경 목적을 설명하며 관련 없는 커밋이 섞였으면 범위를 확인한다.

## 제목과 본문

대상 저장소의 PR 규칙과 PR 템플릿(`.github/pull_request_template.md`, `.github/PULL_REQUEST_TEMPLATE/`, `docs/`, 저장소 루트 순)을 우선한다. 없으면 [기본 템플릿](references/pr-template.md)을 사용한다.

- 제목은 전체 변경을 나타내는 간결한 Conventional Commits 형식으로 작성한다. squash merge가 제목 끝에 PR 번호를 붙이므로 제목에 이슈 번호를 넣지 않는다.
- 목적, 변경 후 동작, 필요한 설계 선택, 실제 실행한 검사와 미검증을 기록한다. 계획한 검사를 통과 결과로 쓰지 않는다.
- Spec, Plan, Issue는 있을 때만 연결한다. 저장소 문서는 head SHA를 고정한 GitHub `blob` 링크를 쓰고 로컬 절대 경로, 인증 정보, 세션 원문을 게시하지 않는다. `Closes #N`은 병합 시 이슈를 닫으므로 종료 의도가 확인됐을 때만 쓰고, 나머지는 `Refs #N`으로 표시한다.
- 작은 변경은 목적과 검증만 남긴다. 파일별 diff 목록과 도구 홍보 문구는 넣지 않는다.
- Draft는 `--draft`, 사용자 지정이나 승인된 파이프라인 설정을 따른다. reviewer, assignee, label, milestone은 명시된 설정만 적용한다.

## 생성

[GitHub 실행 예시](references/github-commands.md)에 따라 본문을 저장소 밖 UTF-8 임시 파일로 준비해 `--body-file`로 전달한다. 생성 직전에 head, base와 Push된 head SHA, 기존 열린 PR을 다시 확인한다. head가 바뀌었으면 변경 분석과 본문을 갱신한다.

생성 후 `gh pr view`로 base 저장소, head, base 브랜치와 head SHA를 확인하고 PR URL, 번호, Draft 여부를 기록한다. 타임아웃, 통신 오류로 성공 여부가 불명확하면 열린 PR을 다시 조회한다. 만들어진 PR이 있으면 재사용하고, 확인할 수 없으면 준비된 본문과 실패 사유를 보존해 반환한다. 생성을 맹목적으로 재시도하지 않는다. Draft를 지원하지 않는 저장소라 실패하면 일반 PR로 바꾸지 않고 사유를 반환한다.

## 리뷰 게시

PR 생성 요청은 리뷰 게시 승인을 포함한다. 상태가 `생성 완료` 또는 `기존 PR 확인`이고 `--no-review`나 리뷰 제외 요청이 없으면, Skill 도구로 `seongho:pr-review`를 `<PR URL> --publish`로 호출한다. 확인된 head SHA를 함께 전달한다.

- `pr-review`는 같은 head SHA에 이미 게시된 리뷰가 있으면 새로 게시하지 않고 기존 링크를 반환한다. 기존 PR을 재사용할 때도 이 규칙으로 중복을 막는다.
- 리뷰 실패나 검토 미완료는 PR 생성 결과를 되돌리지 않는다. 두 결과를 따로 보고한다.
- 리뷰의 필수 수정은 자동으로 고치지 않고 호출자에게 반환한다.

## 반환

- PR 상태: `생성 완료`, `기존 PR 확인`, `초안 작성`, `진행 불가`
- 리뷰 상태: `리뷰 게시`, `기존 리뷰 확인`, `리뷰 생략`, `리뷰 실패`
- PR URL, 번호, Draft 여부, head SHA, 리뷰 결론과 코멘트 링크

저장소, Spec, Plan, 카탈로그 상태를 변경하거나 GitHub 승인, 병합을 수행하지 않는다.
