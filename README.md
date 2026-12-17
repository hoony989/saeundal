# 사은달력 (saeundal)

백화점 사은행사·카드 이벤트·결제수단 혜택의 **조건 교차표**를 정적 HTML로 제공하는 비공식 정리 사이트입니다.
백화점·카드사와 무관하며, 모든 혜택·기간은 각 사 공식 안내가 우선합니다.

- 사이트: `dist/` 정적 출력 (Cloudflare Pages 업로드 대상)
- 원칙: **클라이언트 JS 0** — 모든 팩트는 빌드 시점에 HTML로 생성
- 데이터: `data/events/*.json` (`event.v1`) → 검증 → HTML·Markdown·JSON·sitemap·feed 동시 생성
- 미러: 모든 HTML 경로의 `index.md`, `/api/v1/events.json`, `/changes/feed.xml`

## 문서

| 문서 | 내용 |
|---|---|
| [docs/SPEC.md](docs/SPEC.md) | 1단계 MVP 스펙 (URL 체계·페이지 구조·데이터 스키마·SEO/GEO·CI·배포) |
| [docs/DESIGN.md](docs/DESIGN.md) | 390px 모바일 디자인 기준 (승인된 시안의 토큰·컴포넌트) |
| [design/reference/README.md](design/reference/README.md) | 디자인 기준 시안 원본과 데이터 구분 |

## 로컬 빌드

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m hub.validate     # 데이터 스키마·규칙 검증
python -m hub.build        # dist/ 생성
python -m hub.check        # 내부 링크·HTML·JSON-LD 검사
python -m http.server 8000 -d dist   # http://localhost:8000
```

## 배포

`dist/`는 그대로 Cloudflare Pages에 올릴 수 있는 정적 산출물입니다(`_headers` 포함).
도메인·프로젝트 연결은 운영 단계에서 별도로 설정합니다.

## 정정 요청

공식 안내와 다른 내용을 발견하면 이슈로 알려 주세요. 출처 URL과 확인 시각을 함께 적어 주시면 빠르게 반영합니다.
