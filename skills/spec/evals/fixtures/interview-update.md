# 네트워크 머신 탐색에 대한 변경 결산

- 검토 대상: 네트워크 머신 탐색의 결과가 비어 있을 때의 처리.
- 이전 결정: [탐색 최종 결산](interview-handoff.md)의 기존 동작을 유지한다.
- 계약 근거: [예시 OpenAPI](docs/artifacts/contracts/openapi.yaml)의 `getDiscoveryJob`에서 빈 `candidates` 배열을 반환할 수 있다.
- 미결 사항: 없음.

## 결정 목록

- 완료된 작업의 발견 후보가 없으면 정상 빈 상태를 표시한다.

## 사용자 최종 확인 근거

다음은 테스트에 제공하는 가상 세션 `example-update-session`의 최종 결산에 대한 사용자 응답이다.

> 기존 탐색 동작과 이번 빈 결과 처리 변경을 최종 확인합니다.
