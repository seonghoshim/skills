# 테스트 골격 작성 형식

아래 형식은 실제 테스트 파일에 작성하는 골격에 적용한다. 케이스 선정과 검증 배정은 [테스트 선정 기준](test-policy.md)을 따른다.

## 테스트 파일 구성

테스트 파일 위치, 케이스 선언과 미구현 표시는 프로젝트의 러너와 기존 테스트 관례를 따른다. 케이스 이름에는 확인할 행동이나 기대 결과가 드러나게 적는다. 골격 파일과 케이스의 위치는 [세션 입력](session-input-format.md)에 연결한다. 세션 입력의 조건, 행동, 결과와 AC는 실제 케이스 선언과 일치해야 한다.

## Frontend 골격 예시

Vitest와 Playwright에서는 상위 `describe` 제목에 Spec의 목표를 적고 케이스 선언 바로 앞에 다음 주석을 작성한다.

- `@ac`에는 관련 AC 번호를 적는다. 여러 번호는 공백으로 구분하고, 케이스 제목에도 같은 번호를 모두 넣는다.
- `@given`, `@when`, `@then`에는 각각 조건, 행동, 기대 결과를 적는다. 리뷰어와 테스트 작성자가 이 주석으로 케이스의 의도를 확인한다.

### Vitest 골격

```ts
import { describe, it } from "vitest";

describe("대시보드 전체 현황 조회", () => {
  /**
   * @ac AC-003
   * @given 등록 머신은 Linux 2대, Windows 1대, OS 미확인 1대이고 미등록 Linux 머신이 1대 더 있다
   * @when 등록 머신의 OS별 대수와 비율을 계산한다
   * @then Linux는 2대에 50%, Windows와 OS 미확인은 각각 1대에 25%다
   */
  it.todo("[AC-003] 등록 머신만 OS별 대수와 비율에 포함한다");
});
```

`it.todo` 또는 `test.todo`에 제목만 전달한다. 파일에는 `vitest`에서 가져온 테스트 선언과 설계 주석만 둔다.

### Playwright 골격

승인된 Plan에서 구현 단계에 배정한 Playwright 검증에 적용한다.

```ts
import { test } from "@playwright/test";

test.describe("도메인 탐색", () => {
  /**
   * @ac AC-003 AC-004
   * @given 사용자가 개발 Mock에서 유효한 도메인 탐색 조건을 입력했다
   * @when 탐색을 시작하고 완료될 때까지 확인한다
   * @then 작업 ID와 진행 상태를 확인하고 완료 후 발견된 머신 결과를 볼 수 있다
   */
  test.fixme("[AC-003][AC-004] 탐색의 진행 상태와 완료 결과를 확인한다", async () => {
    // 실행 로직은 개발 단계에서 작성한다.
  });
});
```

`@playwright/test`의 `test`를 가져와 `test.fixme`로 작성한다. 본문에는 주석만 둔다.

## NestJS 서비스 단위 테스트 골격 예시

이 예시는 Vitest를 사용하는 NestJS 프로젝트의 `src/reports/report.service.spec.ts`에 둔다.

```ts
import { describe, it } from "vitest";

describe("ReportService", () => {
  it.todo("[AC-001] 공백만 있는 줄은 집계하지 않는다");
});
```

세션 입력에는 대상 위치를 `src/reports/report.service.spec.ts#[AC-001] 공백만 있는 줄은 집계하지 않는다`로 적는다. 서비스 초기화와 검증 로직은 개발 단계에서 구체화한다.
