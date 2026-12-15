# GitHub 생성 명령

아래 변수는 사용자 입력과 현재 remote에서 확인한 값이다. 예시는 저장소 루트에서 실행한다. `PR_REPO`는 base 저장소(`OWNER/REPO`, GitHub Enterprise는 `HOST/OWNER/REPO`), `PR_HEAD_OWNER`는 head 저장소 소유자, `PR_HEAD`는 head 브랜치 이름이다. 값은 따옴표로 감싼 문자열로 전달하고 셸 코드로 재해석하지 않는다. GitHub 소유자 이름은 대소문자를 구분하지 않고 API는 정식 표기를 돌려주므로, remote URL에서 읽은 `PR_HEAD_OWNER`와는 소문자로 바꿔 비교한다. `PR_HEAD_OWNER`는 jq 식 안에 들어가므로 먼저 GitHub 이름 형식(`^[A-Za-z0-9-]+$`)인지 확인하고, 맞지 않으면 진행하지 않는다. 인증은 `gh auth`를 사용하고 토큰을 출력하지 않는다.

열린 PR을 조회한다. `--head`는 `<owner>:<branch>`를 받지 않으므로 head 저장소 소유자로 다시 거른다.

```bash
gh pr list --repo "$PR_REPO" --state open \
  --head "$PR_HEAD" --base "$PR_BASE" \
  --json number,url,isDraft,headRefOid,headRepositoryOwner \
  --jq "[.[] | select((.headRepositoryOwner.login | ascii_downcase) == (\"$PR_HEAD_OWNER\" | ascii_downcase))]"
```

본문은 저장소 밖 UTF-8 임시 파일에 작성한다. `--head`는 같은 저장소의 브랜치면 `"$PR_HEAD"`, fork면 `"$PR_HEAD_OWNER:$PR_HEAD"`를 쓴다. Draft 요청일 때만 `--draft`를 붙이고, reviewer, assignee, label은 확인된 값만 추가한다.

```bash
# 같은 저장소의 브랜치
gh pr create --repo "$PR_REPO" --base "$PR_BASE" --head "$PR_HEAD" \
  --title "$PR_TITLE" --body-file "$PR_BODY_FILE"

# fork의 브랜치
gh pr create --repo "$PR_REPO" --base "$PR_BASE" --head "$PR_HEAD_OWNER:$PR_HEAD" \
  --title "$PR_TITLE" --body-file "$PR_BODY_FILE"
```

`gh pr create`는 PR URL만 출력한다. 출력된 URL로 결과를 확인한다.

```bash
gh pr view "$PR_URL" \
  --json number,url,isDraft,baseRefName,headRefName,headRefOid,headRepositoryOwner
```

base 브랜치, head 브랜치와 소유자, head SHA를 확인하기 전에는 성공으로 보고하지 않는다. 실패 후 성공 여부 확인에는 처음의 조회 명령을 사용한다.
