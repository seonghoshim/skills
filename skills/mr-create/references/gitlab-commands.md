# GitLab 생성 명령

아래 변수는 사용자 입력, 현재 remote에서 확인한 값이다. 예시는 저장소 루트에서 실행한다. `MR_PROJECT_ID`는 해당 host API에서 확인한 project ID이며 source, target 브랜치와 프로젝트 경로는 문자열 값으로 전달한다. 토큰은 `glab` 인증을 사용하고 출력하지 않는다.

```bash
glab api --hostname "$MR_HOST" --method GET \
  "projects/$MR_PROJECT_ID/merge_requests" \
  -f state=opened -f source_branch="$MR_SOURCE" -f target_branch="$MR_TARGET" \
  --paginate
```

본문을 준비한 뒤 JSON payload를 생성한다. 환경변수나 명령의 값을 셸 코드로 재해석하지 않는다. 본문 파일과 payload는 저장소 밖 임시 경로를 사용한다.

```bash
python3 - "$MR_SOURCE" "$MR_TARGET" "$MR_TITLE" "$MR_BODY_FILE" "$MR_PAYLOAD_FILE" <<'PY'
import json
import sys
from pathlib import Path
source, target, title, body_file, payload_file = sys.argv[1:]
payload = {
    "source_branch": source,
    "target_branch": target,
    "title": title,
    "description": Path(body_file).read_text(encoding="utf-8"),
}
Path(payload_file).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
PY
glab api --hostname "$MR_HOST" --method POST \
  "projects/$MR_PROJECT_ID/merge_requests" --input "$MR_PAYLOAD_FILE"
```

Draft 요청은 제목에 `Draft:`를 붙인다. 추가 옵션은 확인된 값만 payload에 넣는다. 실패 후 성공 여부 확인에는 처음의 조회 명령을 사용한다. 생성된 MR의 URL, project, source, target을 확인하기 전 성공으로 보고하지 않는다.
