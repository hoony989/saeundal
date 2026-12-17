# 디자인 기준 — 390px 모바일 시안 기반

기준 원본: `design/reference/home.html`, `design/reference/dept_shinsegae.html`
(승인된 390px 모바일 시안. 데이터 구분은 `design/reference/README.md` 참고)

템플릿은 이 두 화면의 **레이아웃·간격·타이포·색**을 그대로 계승한다. 새로 디자인하지 말고, 시안에 없는 컴포넌트가 필요하면 같은 토큰으로 최소한만 추가한다.

## 1. 기본 규칙

- 모바일 퍼스트. 기준 뷰포트 **390×844**, 가로 스크롤 0(가로 넘침 요소 금지).
- 컨테이너 `.app { max-width:430px; margin:0 auto }` — 데스크톱에서도 가운데 컬럼 유지(좌우 배경 `--bg`).
- `word-break:keep-all; overflow-wrap:anywhere` — 한국어 줄바꿈.
- 숫자에는 `.num { font-variant-numeric:tabular-nums }`.
- **클라이언트 JS 0.** 인터랙션은 링크 이동과 CSS만.
- 폰트: Pretendard (400/500/600/700). 시안은 로컬 `.otf`를 썼지만 실제 사이트는 CDN을 쓴다:
  `https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.css`
  폴백: `'Noto Sans CJK KR','Apple SD Gothic Neo',system-ui,sans-serif`.

## 2. 색 토큰 (`:root`)

```
--bg:#e8ecf3; --app:#f2f4f8; --paper:#ffffff;
--ink:#0f172a; --ink2:#334155; --mute:#64748b; --faint:#94a3b8;
--line:#e3e8f0; --line2:#cbd5e1;
--accent:#2557d6; --accent-ink:#1c44ad; --accent-soft:#eaf0ff; --accent-line:#c3d5fb;
--ok:#0a7a5c;   --ok-soft:#e2f5ee;   --ok-line:#b4e2d3;      /* 진행 중 */
--warn:#b45309; --warn-soft:#fef2df; --warn-line:#f5d6a7;    /* 마감 임박·제외 조건 */
--danger:#b42318; --danger-soft:#fdecea;                     /* 취소·오류 */
--mock:#6d28d9; --mock-soft:#f1ebfe; --mock-line:#dccbfb;    /* 발표 전·자리표시자 */
--real:#0f766e; --real-soft:#e1f5f2; --real-line:#b0e0d9;    /* 실측 확인 데이터 */
```

카드사/백화점 브랜드 칩 색(`.issuer.sh|hy|ss|kb|hn|lt|simple`)은 시안 값을 그대로: `#1d4ed8`, `#1f2937`, `#0369a1`, `#b45309`, `#0a7a5c`, `#be123c`, `#334155`, 백화점 자체는 `#0f766e`.

## 3. 타이포 스케일

| 용도 | 크기/굵기 | 비고 |
|---|---|---|
| H1 (페이지 제목) | 21px / 700 / `-0.03em` | 허브 첫 화면은 강조 숫자 `em` 26px `--accent` |
| 섹션 H2 | 15~16.5px / 700 | `.sechead h2`, `.xsec-h h2` |
| 카드 제목 h3 | 13.5px / 700 | |
| 본문 | 12.5px / 400~600 | 답변 리스트 12.5px |
| 라벨·캡션 | 10.5~11.5px / 500~600 | 메타 줄, 표 헤더 10.5px |
| 배지·태그 | 9.5~10.5px / 700 | |
| 금액 강조 | 13px / 700 `--accent-ink` (구간 카드), 21px / 700 (요약 숫자) | |

## 4. 컴포넌트 (시안 클래스명 유지)

1. **`.topbar`** — sticky, 높이 52px, 반투명 흰 배경 + blur, 하단 1px `--line`. 좌측 브랜드(마크 27×27 라운드 8, 그라디언트 `#2f63e6→#1c44ad`, 달력+체크 SVG), 우측 `YYYY-MM-DD 기준` 필 (`.asof`, 11px, 초록 점).
2. **`.crumb`** — 경로 11px, 우측에 실제 경로 문자열 `.path`(mono 9.5px `--faint`).
3. **`.meta`** — 최종 확인 / 마지막 변경 / 공식 출처 N / 비공식 정리. 10.5px, 값은 600 `--ink2`.
4. **`.answer`** (3줄 답변) — 흰 카드, 좌측 3px `--accent` 보더, 상단 `3줄 답변` 라벨(`--accent-soft` 배경) + 우측 확인 시각. `<ol>` 3항목, 앞에 14px 원형 번호.
5. **`.pitfalls`** (틀리기 쉬운 제외 조건) — 배경 `#fffdf7`, 테두리 `--warn-line`, 제목에 `!` 원형 아이콘, 항목은 `·` 점 불릿(4px), 핵심어 `<b>`.
6. **`.xsec` + `.xcard`** (조건 교차표) — 섹션 제목 + 캡션(산정 기준 1줄) + 범례. 카드마다 머리(브랜드 칩 + h3 + 태그), `dl.xrow` 2열 그리드(`dt` 54px 라벨 / `dd` 값, `sub` 보조줄), 금액 구간은 2열 타일(`.tier`: `200만↑` + `14만R`), 하단 점선 구분 + 출처 줄 + `원문 보기`.
7. **`.sec` + `.tbl`** (변경 이력) — 라운드 12px 카드 안의 표, `table-layout:fixed`, `thead` 배경 `#f8fafc`, 일시 열 74px·항목 열 72px.
8. **`.src-item`** (공식 출처) — 기관명/확인 시각/문서 제목/URL(mono 10px, `--accent`, 줄바꿈 허용).
9. **`.disclaim`** — `#f8fafc` 카드, 10.5px `--mute`, 정정 요청 경로는 mono.
10. **`.mb`, `.mbadges`** (미러 배지) — mono 10.5px, 앞에 `MD` / `{ }` / `XML` 작은 태그.
11. **`.monthnav`** — 이전 달 / 다음 달 2열 버튼(높이 36px), 다음 달이 발표 전이면 `--accent-soft` 배경 + `발표 전` 문구.
12. **허브 전용**: `.stats` 3칸 요약(진행 중/예정/이번 주 마감 — 각 21px 숫자), `.chips` 필터 칩(현재 선택은 `--ink` 배경 흰 글자), `.depts` 3열 백화점 카드, `.block`/`.ev` 행사 리스트, `.igrid`/`.icard` 카드사 3열 그리드, `.mirror` 미러 안내 카드.

## 5. 태그·상태 표기

- 상태: `.st.on` 진행 중(초록) · `.st.up` 예정(D-n, 파랑) · `.st.soon` 이번 주 마감(주황) · `ended` 회색 · `cancelled` 빨강.
- 데이터 구분: `.tag.real` **실측 확인** / `.tag.mock` **발표 전·자리표시자**. 실제 사이트에서는 "디자인 시안" 문구·`mocknote`를 쓰지 않고, `data_kind`에 따라 `실측 확인` / `발표 전` 태그만 붙인다.
- 금액 표기: `200만↑`, `14만R`, `5%`, `1인 1회` 처럼 단위 포함. 범위는 `이상/미만` 명시.

## 6. 레이아웃 간격

- 화면 좌우 여백 14px, 섹션 간 12~18px, 카드 내부 9~12px, 카드 라운드 12~14px, 칩·배지 라운드 999px(작은 태그는 5~8px).
- 카드 그림자: `0 1px 2px rgba(15,23,42,.03)` — 과한 그림자 금지.

## 7. 검증

- 390px에서 `documentElement.scrollWidth === 390` (가로 넘침 0).
- `<script>` 태그 0개.
- 페이지 상단부터 답변→제외조건→교차표 순서가 스크롤 1~2화면 안에 들어오는지 확인.
