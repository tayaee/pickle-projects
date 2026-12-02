# NecroTerm 94 — 로컬 데모

취소된 **Kiroween 2026**(Resurrection + Costume Contest) 콘셉트를 제출 없이 체험할 수 있게 만든 로컬 데모입니다.
실제 Kiroween 제출물이 아니라, 그때 만들었을 앱을 그대로 동작시켜 보는 화면입니다.

## 여는 법

- Pickle 앱의 **NecroTerm 94** 미니앱 탭에서 바로 열립니다 (폰·데스크톱).
- 파일만 필요하면 `index.html` 하나로 완결됩니다. 외부 스크립트·폰트·이미지 없음.

## 무엇을 할 수 있나

| 영역 | 조작 |
| --- | --- |
| 터미널 | `help` `ls` `cat <파일>` `scan` `ps` `exorcise <pid>` `theme green\|amber` `crt on\|off` `kiro` `hex` `clear` `reset` |
| GHOST DAEMON | 유령 7개 카드를 눌러 로그·메모리 확인, `정화 의식`으로 해방 |
| .KIRO | 스펙·스티어링·훅 JSON을 탭으로 열람 (실제 `.kiro/` 파일과 동일 내용) |
| HEX EXORCISM | 30초 안에 16진수 해독/주소 매칭. 3연속부터 콤보 x2 |

- PID `4096`은 봉인되어 있어 HEX 퍼즐에서 영혼 3개를 해방해야 정화할 수 있습니다.
- 7개를 모두 해방하면 엔딩이 출력됩니다.

## 검증

```bash
python3 tools/embed_files.py          # .kiro 파일을 index.html에 주입 (수정 후 재실행)
python3 tools/dom_smoke_test.py       # DOM 스모크 테스트 38개 (quickjs 필요)
```

`tools/dom_smoke_test.py`는 부팅 → help → ls/cat → scan → 정화 → kiro 열람 → 퍼즐 정답 →
봉인 해제 → 엔딩 → 테마/CRT → reset까지 실제 스크립트를 실행해 확인합니다.

## 구성

    index.html              자기완결 페이지 (약 90KB)
    .kiro/specs/app-spec.md  요구사항 · 수용 기준 AC-1..AC-12 · 태스크
    .kiro/steering/theme.md  테마·카피·금지 규칙
    .kiro/hooks/*.json       Kiro 훅 3종
    AUTOEXEC.BAT GHOSTS.LOG README.TXT  터미널 안에서 cat으로 읽히는 파일들
