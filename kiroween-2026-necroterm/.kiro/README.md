# .kiro/

이 폴더는 Kiroween 2026 (Resurrection + Costume Contest) 제출 구조를 그대로 흉내 낸 것입니다.
앱 안의 `KIRO` 탭에서 이 파일들을 그대로 열어볼 수 있습니다.

## 구성

    .kiro/
    |-- specs/
    |   `-- app-spec.md        요구사항, 수용 기준, 태스크
    |-- steering/
    |   `-- theme.md           모든 작업에 항상 포함되는 테마 규칙
    `-- hooks/
        |-- exorcise-guard.json  유령 기록이 바뀌면 스펙과 대조 (fileEdited)
        |-- hex-seal.json        사용자가 수동으로 봉인 검증 (userTriggered)
        `-- spec-sync.json       스펙 변경 시 구현 태스크 대조 (fileEdited)

## 흐름

1. `steering/theme.md`가 항상 컨텍스트에 포함되어 색·카피·금지 규칙을 고정한다.
2. `specs/app-spec.md`의 수용 기준(AC-1 ~ AC-12)이 구현의 판정 기준이 된다.
3. 훅이 파일 변경을 감지해 에이전트에게 검사를 요청한다.
4. 구현이 끝나면 8장 태스크 체크리스트를 갱신한다.

## 참고

- 이 앱은 시뮬레이션입니다. 어떤 명령도 실제 프로세스를 종료하지 않습니다.
- 외부 네트워크를 쓰지 않습니다. 파일 하나로 완결됩니다.
