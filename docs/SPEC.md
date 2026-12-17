# 1단계 MVP 스펙 — 사은달력

> 이 문서는 1단계 MVP(정적 사이트 뼈대 + 데이터 파이프라인 골격)의 요구사항입니다.
> 구현은 이 문서와 `docs/DESIGN.md`, `design/reference/` 시안을 기준으로 합니다.

## 0. 목표와 원칙

**목표**: AI 검색·에이전트가 인용할 수 있는, 백화점 사은행사·카드 이벤트·결제수단 혜택의 **조건 교차표** 정적 사이트를 만든다. 사람이 읽어도 바로 답이 되는 페이지여야 한다.

| 원칙 | 구현 |
|---|---|
| JS 0 | 클라이언트 스크립트 없음. 빌드 시점에 모든 팩트를 HTML로 렌더. (분석 태그도 1단계에서는 넣지 않음) |
| 팩트는 텍스트로 | 표·문장으로만 쓴다. 이미지에 수치를 넣지 않는다. |
| 한 팩트에 한 출처 | 표의 모든 행에 출처 URL과 확인 시각을 표기 |
| 확인 시각 ≠ 변경 시각 | `verified_at`(매 실행 갱신)과 `last_changed_at`(팩트 변경 시에만) 분리. sitemap `lastmod`는 `last_changed_at`만 사용 |
| 자기완결 문장 | "이번 주", "위 행사" 같은 지시어 금지. 주체·절대 날짜·조건·혜택을 한 문장에 |
| 부정문 명시 | "체크카드 제외", "지류 상품권이 아니라 포인트"처럼 제외·정정 조건을 먼저 |
| 비공식 고지 | 백화점·카드사와 무관한 정리 사이트임을 모든 페이지에 표기 |

## 1. URL 체계 (1단계 범위)

규칙: 소문자 영문 slug, **끝 슬래시 통일**, 쿼리 파라미터 없음, `YYYY-MM` 표기, 종료된 행사도 404로 지우지 않고 '종료' 상태로 유지.

```
/                                             허브 인덱스 (이번 달 + 다음 달 진입)
/dept/{shinsegae|hyundai|lotte}/2026-12/      백화점 월간 상세
/dept/{shinsegae|hyundai|lotte}/2027-01/      발표 전 선점 페이지(상태 안내 + 확인 시각)
/card/{shinhan|hyundai|samsung|kb|lotte|hana}/2026-12/   카드사 월간
/rules/giftcard/                              상품권 공식 환불·유효기간 규정 정리
/changes/                                     변경 이력 피드 페이지 (+ /changes/feed.xml)
/about/methodology/                           수집·검수 방법, 정정 요청 경로
/sources/                                     출처 레지스트리
/sitemap.xml  /robots.txt  /llms.txt
/api/v1/events.json                           전체 활성 행사 JSON
/api/v1/events/{event_id}.json                행사 단건 JSON
{모든 HTML 경로}/index.md                     마크다운 미러
```

- 1단계에서 만들지 않는 것: 행사 단건 상세(`/dept/{dept}/{YYYY-MM}/{slug}/`), 반복 행사 허브, 지점 페이지, 간편결제 허브, 면세점. (2단계)
- 카드사 월간 페이지는 해당 월에 행사가 0건이면 만들지 않거나 `noindex` 처리한다(얇은 페이지 방지).
- `rules/giftcard/`는 **공식 규정(환불·유효기간·사용처)** 만 다룬다. 상품권 현금화·상테크·할인 매입 같은 내용은 쓰지 않는다.

## 2. 페이지 표준 구조 (모든 상세·월간 페이지)

위에서부터 이 순서로 렌더한다. 마크업 클래스·레이아웃은 `docs/DESIGN.md`를 따른다.

1. **상단 바** — 브랜드, `YYYY-MM-DD 기준` 배지, (상세 페이지) 뒤로가기
2. **경로 안내(crumb)** — `사은달력 › 신세계백화점 › 2026년 12월` + 실제 경로 문자열
3. **H1** — 질의형 + 연·월 (예: "신세계백화점 12월 사은행사")
4. **메타 줄** — 최종 확인 시각 / 마지막 변경 시각 / 공식 출처 건수 / 비공식 정리 표기
5. **답변형 3줄 요약** (`#answer`) — ①행사 건수·대표 행사 ②대표 금액 구간·증정 형태 ③가장 많이 틀리는 제외 조건
6. **틀리기 쉬운 제외 조건** (`#pitfalls`) — 부정문 리스트. 각 항목은 `<b>`로 핵심어 강조
7. **조건 교차표** (`#tiers`) — 카드사/행사별 카드. 표의 행은 고유 앵커(`#r1`, `#r2` … 또는 `#r-{issuer}`)를 갖는다
8. **변경 이력** (`#changelog`) — 일시 / 항목 / 이전 → 이후 / 출처
9. **공식 출처** (`#sources`) — 기관명·문서 제목·URL·확인 시각
10. **면책** — "비공식 정리, 공식 안내 우선", 정정 요청 경로
11. **미러 배지** — `.md` / `.json` / `feed.xml` / `sources` 링크
12. **월 이동 내비** — 이전 달 / 다음 달(발표 전이면 "발표 전" 표기)

페이지 하단에 `<link rel="alternate" type="text/markdown" href="index.md">`, `<link rel="alternate" type="application/json" href="/api/v1/events/{...}.json">`를 넣는다.

## 3. 데이터 스키마 (`event.v1`)

`data/events/{event_id}.json` 한 파일 = 행사 하나.

필수 필드:

| 필드 | 타입 | 설명 |
|---|---|---|
| `id` | string | `^[a-z0-9-]+$`. 예: `shinsegae-2026-12-shinhan-5mazing` |
| `dept` | enum | `shinsegae` \| `hyundai` \| `lotte` \| `card` \| `policy` |
| `issuer` | string | 카드사·백화점 slug (`shinhan`, `hyundai`, `samsung`, `kb`, `lotte`, `hana`, `shinsegae`, …) |
| `title` | string | 화면 표기 제목 |
| `title_official` | string \| null | 공식 원문 제목 |
| `start_date`, `end_date` | date | `YYYY-MM-DD` |
| `sub_periods` | array | 하위 기간 `{id, label, start, end}` (없으면 빈 배열) |
| `tiers` | array | 금액 구간: `{branch_group, threshold_krw, upper_krw, benefit_form, value_krw, rate_pct, unit_label, basis, evidence}` |
| `exclusions` | string[] | 제외 조건 (부정문 형태) |
| `requirements` | string[] | 참여·산정 요건 |
| `source_url` | string | 대표 공식 출처 URL |
| `sources` | array | `{url, publisher, source_class, retrieved_at}` — `source_class`는 `S1`~`S6` |
| `verified_at` | datetime | 마지막 확인 시각 (ISO 8601, `+09:00`) |
| `last_changed_at` | datetime | 팩트가 바뀐 시각 |
| `evidence` | string | 이 행사의 수치 근거를 원문에서 인용한 문장(또는 요약) |
| `status` | enum | `announced` \| `upcoming` \| `active` \| `ended` \| `cancelled` |
| `verification_state` | enum | `auto` \| `needs_review` \| `verified` \| `conflict` |
| `data_kind` | enum | **`verified`** \| **`placeholder`** — 실제 확인 데이터와 자리표시자를 반드시 구분 |

- `benefit_form`: `paper_gift_card` \| `mobile_gift_card` \| `point` \| `cashback` \| `billing_discount` \| `coupon` \| `installment` \| `gift_item`
- `basis`: `same_day` \| `period_cumulative` \| `single_receipt`
- **게시 규칙**: `verification_state == "verified"`인 행사만 금액·기간을 노출한다. `auto`/`needs_review`는 행사명과 원문 링크만 노출하고 "검수 중"으로 표시한다.
- `data_kind == "placeholder"`인 행사는 화면에 **"발표 전"** 배지와 "공식 발표 전 자리표시자" 문구를 붙이고, 금액 구간은 비운다.

### 검증 규칙 (`hub.validate`)

1. 필수 필드 존재, `id` 패턴, 날짜 형식
2. `start_date <= end_date`, `sub_periods` ⊂ 전체 기간
3. `tiers`의 `threshold_krw` 단조 증가, `upper_krw > threshold_krw` 또는 `null`
4. `benefit_form == "point"` 등에서 `value_krw`가 있으면 `unit_label` 필수
5. `verified` 상태인데 `sources`가 비었거나 `source_url`이 `http(s)`가 아니면 실패
6. `placeholder`인데 `tiers`에 값이 있으면 실패
7. `verified_at < last_changed_at`이면 실패

## 4. 시드 데이터 (1단계)

- **실측(verified)**: 공개 공식 페이지에서 실제로 확인한 행사만. 최소 1건 이상 — 신한카드 '신세계 5MAZING 카드 페스타'(2026-02 회차) 공식 페이지 구조를 참고해 `verified` 예시를 만든다. `evidence`에 원문 문장을 남긴다.
- **자리표시자(placeholder)**: 2026-12·2027-01 월간 페이지 골격을 만들기 위한 항목. 제목만 있고 수치는 비운다.
- **금지**: 확인하지 않은 수치·기간을 그럴듯하게 채워 넣지 않는다. 시드 데이터도 위 규칙을 지킨다.
- 목표: 빌드 결과 **15~20개 이상의 HTML 페이지**가 생성되고 내부 링크 깨짐 0건.

## 5. SEO / GEO 메타

- `<link rel="canonical">` — 경로 기반 절대 URL (사이트 기본 URL은 빌드 설정 변수, 기본값 `https://saeundal.pages.dev`)
- JSON-LD (`@graph`): `WebPage` (+ `dateModified`, `isBasedOn` = 공식 출처) + `ItemList`/`Offer`(행사) + `Dataset`(JSON 미러) + `BreadcrumbList`
- **`Event`·`SaleEvent` 마크업 금지** (구글 이벤트 구조화 데이터 가이드: 단기 구매 기회를 Event로 마크업하지 말 것)
- `/sitemap.xml` — `lastmod`는 `last_changed_at`만. (섹션 분할은 2단계)
- `/robots.txt` — 전체 허용 + 아래 크롤러 명시 허용: `Googlebot`, `Bingbot`, `Yeti`, `OAI-SearchBot`, `ChatGPT-User`, `Claude-SearchBot`, `Claude-User`, `PerplexityBot`, `Perplexity-User`. `Sitemap:` 줄 포함
- `/llms.txt` — 사이트 소개 + 주요 허브 링크 10개 + API·MD 미러 안내 + 정정 요청 경로 (30줄 이내)
- `/changes/feed.xml` — Atom 피드 (최근 변경 이력)
- `.md` 미러와 `/api/*`는 `_headers`에서 `X-Robots-Tag: noindex` 처리

## 6. 빌드·CI

- 빌드: Python + Jinja2. `hub/` 패키지에 `validate`, `build`, `check` 모듈. `requirements.txt` 고정 버전.
- `dist/` 산출물: HTML, `index.md` 미러, `api/v1/*.json`, `sitemap.xml`, `robots.txt`, `llms.txt`, `changes/feed.xml`, `_headers`, 정적 CSS.
- **GitHub Actions (`.github/workflows/ci.yml`)** — PR과 main push에서 실행:
  1. `python -m hub.validate`
  2. `python -m hub.build`
  3. `python -m hub.check` — 내부 링크(상대/절대 경로) 깨짐 0건, HTML 파싱 오류 0건, JSON-LD 파싱·필수 필드 검사, sitemap URL이 실제 생성 파일과 일치
  4. 출력 페이지 수를 로그에 남기고 15개 미만이면 실패
- Python 3.12, 의존성은 `requirements.txt`(jinja2, jsonschema, beautifulsoup4, lxml 등)만 사용.

## 7. Cloudflare Pages 준비

- `dist/`가 곧 배포 루트. `_headers`에 미러·API `noindex`, `Cache-Control` 규칙 포함.
- 빌드 명령·출력 경로를 README에 적는다. **실제 Cloudflare 프로젝트 생성·도메인 구매는 이번 범위가 아니다.**

## 8. 하지 말 것

- 개인정보(이름·회사·보유 카드·거주지·다른 프로젝트명)를 코드·데이터·문서·커밋 메시지에 넣지 않는다. 저장소는 공개다.
- 확인하지 않은 수치, 존재하지 않는 URL, 가짜 출처를 만들지 않는다.
- 상품권 현금화·상테크·매입 할인 정보를 쓰지 않는다.
- 클라이언트 JS, 폼, 로그인, DB를 넣지 않는다(1단계).
