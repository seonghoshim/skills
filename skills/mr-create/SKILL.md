---
name: mr-create
description: Push된 변경으로 GitLab MR을 생성하거나 동일 source, target의 기존 MR을 재사용한다. MR 생성 요청이나 승인된 파이프라인의 MR 생성 단계에서 사용하며 코드 작성, 커밋, 리뷰, 승인, 병합은 수행하지 않는다.
---

# mr-create

변경 목적과 실제 검증 결과를 설명하는 MR을 생성한다. GitLab 호출은 `glab`을 사용한다.

## 대상 확인

- 사용자 요청, 현재 Git remote에서 GitLab host, project, source branch를 확인한다. 제품 자료는 확인된 `targetRoot` 기준으로 읽으며 Git repo root와 같다고 가정하지 않는다.
- target branch는 명시된 입력, 같은 작업의 승인 기록을 재사용한다. 없거나 충돌할 때만 사용자에게 확인하며 기본 브랜치를 추측하지 않는다.
- source와 target이 다르고 원격에 존재하는지, source의 Push된 SHA가 생성하려는 코드 기준과 일치하는지 확인한다. 미커밋 변경은 MR에 포함되지 않음을 알리고 자동 커밋하지 않는다. Push가 필요하면 승인된 커밋, Push 단계로 반환한다.
- MR 생성 요청 또는 생성까지 포함한 파이프라인 승인 근거가 있어야 외부 생성을 수행한다. 제목, 본문 작성만 요청한 경우 초안만 반환한다.

## 기존 MR과 변경 분석

같은 host, project, source, target의 **열린 MR**을 먼저 조회한다. 하나면 기존 URL, Draft 여부를 반환하며 본문을 덮어쓰지 않는다. 둘 이상이면 대상을 식별할 정보를 반환한다. 닫히거나 병합된 MR은 자동 재개하지 않는다.

원격 refs를 갱신하고 source, target SHA를 고정한다. `git diff <target-sha>...<source-sha>`로 변경을, `git log <target-sha>..<source-sha>`로 source 쪽 커밋을 확인한다. 비어 있는 diff로 MR을 만들지 않는다. 전체 변경 목적을 설명하며 관련 없는 커밋이 섞였으면 범위를 확인한다.

## 제목과 본문

대상 저장소의 MR 규칙과 `.gitlab/merge_request_templates/`를 우선한다. 없으면 [기본 템플릿](references/mr-template.md)을 사용한다.

- 제목은 전체 변경을 나타내는 간결한 Conventional Commits 형식으로 작성한다.
- 목적, 변경 후 동작, 필요한 설계 선택, 실제 실행한 검사와 미검증을 기록한다. 계획한 검사를 통과 결과로 쓰지 않는다.
- Spec, Plan, Issue는 있을 때만 연결한다. 저장소 문서는 GitLab에서 열리는 링크를 쓰고 로컬 절대 경로, 인증 정보, 세션 원문을 게시하지 않는다.
- 작은 변경은 목적과 검증만 남긴다. 파일별 diff 목록과 도구 홍보 문구는 넣지 않는다.
- Draft는 사용자 지정이나 승인된 파이프라인 설정을 따른다. reviewer, assignee, label, squash, source 삭제 옵션은 명시된 설정만 적용한다.

## 생성과 반환

[GitLab 실행 예시](references/gitlab-commands.md)에 따라 본문을 임시 UTF-8 파일로 준비하고 구조화 JSON으로 전달한다. 생성 직전에 source, target과 Push된 source SHA, 기존 열린 MR을 다시 확인한다. source가 바뀌었으면 변경 분석과 본문을 갱신한다.

생성 응답의 project, source, target을 확인하고 MR URL, 번호, Draft 여부를 반환한다. 타임아웃, 통신 오류로 성공 여부가 불명확하면 열린 MR을 다시 조회한다. 만들어진 MR이 있으면 재사용하고, 확인할 수 없으면 준비된 본문과 실패 사유를 보존해 반환한다. POST를 맹목적으로 재시도하지 않는다.

반환 상태는 `생성 완료`, `기존 MR 확인`, `초안 작성`, `진행 불가`다. 저장소, Spec, Plan, 카탈로그 상태를 변경하거나 리뷰, GitLab 승인, 병합을 수행하지 않는다.
