"""정적 사이트 빌드: dist/ 에 HTML·MD·JSON·sitemap·feed·헤더를 생성한다."""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from . import model

ROOT = model.ROOT
DIST = ROOT / "dist"
SITE_BASE = os.environ.get("SITE_BASE", "https://saeundal.pages.dev").rstrip("/")
BUILD_DATE = date.fromisoformat(os.environ.get("BUILD_DATE", "2026-12-17"))

TODAY = BUILD_DATE


def display_url(url: str) -> str:
    return re.sub(r"^https?://", "", url).rstrip("/")


def strip_tags(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def short_title(event: dict) -> str:
    return event["title"].split(" — ")[0]


def event_view(event: dict) -> dict:
    chip_cls, chip_name = model.issuer_chip(event["issuer"])
    groups = []
    for g in model.tier_groups(event):
        tiles = [
            {
                "id": f"{event['id']}-{t['rule_id']}",
                "threshold": model.threshold_text(t),
                "benefit": model.benefit_text(t),
            }
            for t in g["tiers"]
        ]
        branches = model.branch_group_branches(event, g["branch_group"])
        basis_ko = {"same_day": "당일", "period_cumulative": "기간 합산", "single_receipt": "단일 결제"}[g["tiers"][0]["basis"]]
        scope_ko = {"single_brand": "단일 브랜드", "all_brands": "전 브랜드", "category": "카테고리"}.get(g["tiers"][0].get("scope"), "")
        period = ""
        if g["sub_period"]:
            for sp in event.get("sub_periods", []):
                if sp["id"] == g["sub_period"]:
                    period = sp["label"]
        groups.append(
            {
                "tiles": tiles,
                "branches": branches,
                "group_id": g["branch_group"],
                "caption": " · ".join([x for x in [basis_ko, scope_ko, period] if x]),
                "max_value": g["max_benefit"],
                "max_text": model.man(g["max_benefit"]),
            }
        )
    first_tile = groups[0]["tiles"][0] if groups and groups[0]["tiles"] else None
    max_group = max(groups, key=lambda g: g["max_value"]) if groups else None
    max_text = ""
    if max_group and max_group["max_value"] > 0:
        max_text = max_group["max_text"] + (event["tiers"][0].get("unit_label") or "")
    sources = [
        {**s, "display_url": display_url(s["url"]), "retrieved_short": model.dt_short(s["retrieved_at"])}
        for s in event["sources"]
    ]
    return {
        "raw": event,
        "id": event["id"],
        "title": short_title(event),
        "full_title": event["title"],
        "chip_cls": chip_cls,
        "chip_name": chip_name,
        "status": model.status_chip(event, TODAY),
        "start": event["start_date"],
        "end": event["end_date"],
        "start_short": model.d_short(event["start_date"]),
        "end_short": model.d_short(event["end_date"]),
        "start_iso": event["start_date"],
        "end_iso": event["end_date"],
        "sub_periods": event.get("sub_periods", []),
        "period_text": event["start_date"] + " ~ " + event["end_date"],
        "groups": groups,
        "first_threshold": first_tile["threshold"] if first_tile else "-",
        "first_benefit": first_tile["benefit"] if first_tile else "-",
        "max_text": max_text,
        "tiles_text": " / ".join(t["threshold"] + " " + t["benefit"] for g in groups for t in g["tiles"]),
        "tiers": event["tiers"],
        "exclusions": event["exclusions"],
        "requirements": event.get("requirements", []),
        "limits": event.get("limits", {}),
        "source_url": event["source_url"],
        "sources": sources,
        "verified_short": model.dt_short(event["verified_at"]),
        "verified_iso": event["verified_at"],
        "changed_short": model.dt_short(event.get("last_changed_at") or event["verified_at"]),
        "evidence": event["evidence"],
        "data_kind": event["data_kind"],
        "data_tag": {"cls": "real", "label": "실측 확인"} if event["data_kind"] == "verified" else {"cls": "mock", "label": "발표 전"},
        "verified": event["verification_state"] == "verified",
    }


def changelog_rows(events: list[dict]) -> list[dict]:
    rows = []
    for e in events:
        for c in e.get("changelog", []):
            rows.append(
                {
                    "at": c["at"],
                    "at_short": model.dt_short(c["at"]),
                    "field_label": " ".join(short_title(e).split()[:2]),
                    "summary": c["summary"],
                    "source_url": c.get("source_url"),
                }
            )
    rows.sort(key=lambda r: r["at"], reverse=True)
    return rows


def collect_sources(events: list[dict]) -> list[dict]:
    seen = {}
    for e in events:
        for s in e["sources"]:
            if s["url"] in seen:
                continue
            seen[s["url"]] = {**s, "display_url": display_url(s["url"]), "retrieved_short": model.dt_short(s["retrieved_at"])}
    return list(seen.values())


def jsonld_webpage(ctx: dict) -> str:
    graph = [
        {
            "@type": "WebPage",
            "@id": f"{SITE_BASE}{ctx['path']}#webpage",
            "url": f"{SITE_BASE}{ctx['path']}",
            "name": ctx["title"],
            "description": ctx["description"],
            "inLanguage": "ko-KR",
            "dateModified": ctx["changed_iso"],
            "isBasedOn": ctx["source_urls"],
            "publisher": {"@type": "Organization", "name": "사은달력", "url": SITE_BASE},
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": it["label"], "item": SITE_BASE + it["href"]}
                for i, it in enumerate(ctx["crumbs"])
                if it.get("href")
            ],
        },
    ]
    offers = []
    for ev in ctx.get("events", []):
        if not ev["verified"] or not ev["tiers"]:
            continue
        for t in ev["tiers"]:
            offers.append(
                {
                    "@type": "Offer",
                    "name": f"{ev['title']} — {model.threshold_text(t)} {model.benefit_text(t)}",
                    "description": " · ".join(ev["exclusions"][:3]),
                    "validFrom": ev["start_iso"],
                    "validThrough": ev["end_iso"],
                    "eligibleTransactionVolume": {
                        "@type": "PriceSpecification",
                        "minPrice": t["threshold_krw"],
                        "priceCurrency": "KRW",
                    },
                    "url": f"{SITE_BASE}{ctx['path']}#{ev['id']}",
                    "offeredBy": {"@type": "Organization", "name": ev["chip_name"]},
                }
            )
    if offers:
        graph.append(
            {
                "@type": "ItemList",
                "@id": f"{SITE_BASE}{ctx['path']}#offers",
                "numberOfItems": len(offers),
                "itemListElement": [
                    {"@type": "ListItem", "position": i + 1, "item": o} for i, o in enumerate(offers)
                ],
            }
        )
    if ctx.get("events"):
        graph.append(
            {
                "@type": "Dataset",
                "name": ctx["title"] + " 조건 데이터",
                "description": "행사·금액 구간·제외 조건·출처·확인 시각",
                "temporalCoverage": ctx.get("coverage", ""),
                "dateModified": ctx["changed_iso"],
                "license": f"{SITE_BASE}/about/methodology/",
                "distribution": [
                    {
                        "@type": "DataDownload",
                        "encodingFormat": "application/json",
                        "contentUrl": f"{SITE_BASE}{ctx['json_href']}",
                    }
                ],
            }
        )
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=None)


def write(path: str, content: str) -> None:
    target = DIST / path.lstrip("/")
    if path.endswith("/"):
        target = target / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


# ── 마크다운 미러 ────────────────────────────────────────────────
def md_page(ctx: dict, blocks: dict) -> str:
    lines = [f"# {ctx['md_title']}", ""]
    lines.append(f"최종 확인 {ctx['verified_full']} · 마지막 변경 {ctx['changed_full']} · 공식 출처 {ctx['source_count']}건 · 비공식 정리")
    lines.append("")
    if blocks.get("answer"):
        lines.append("## 3줄 답변")
        for i, line in enumerate(blocks["answer"], 1):
            lines.append(f"{i}. {strip_tags(line)}")
        lines.append("")
    if blocks.get("pitfalls"):
        lines.append("## 틀리기 쉬운 제외 조건")
        for it in blocks["pitfalls"]:
            lines.append(f"- {strip_tags(it)}")
        lines.append("")
    if blocks.get("table"):
        lines.append("## 조건 교차표")
        lines.append("")
        lines.append("| 행사 | 카드사·백화점 | 기간 | 금액 구간 | 혜택 | 제외 조건 | 출처 |")
        lines.append("|---|---|---|---|---|---|---|")
        for row in blocks["table"]:
            lines.append("| " + " | ".join(c.replace("|", "/") for c in row) + " |")
        lines.append("")
    if blocks.get("changelog"):
        lines.append("## 변경 이력")
        for r in blocks["changelog"]:
            lines.append(f"- {r['at_short']} · {r['field_label']} · {r['summary']}")
        lines.append("")
    if blocks.get("sources"):
        lines.append("## 공식 출처")
        for s in blocks["sources"]:
            lines.append(f"- {s['publisher']} — {s.get('title') or s['display_url']} ({s['retrieved_short']} 확인) {s['url']}")
        lines.append("")
    lines.append("> 사은달력은 백화점·카드사와 무관한 비공식 정리 사이트입니다. 혜택·기간은 각 사 공식 안내가 우선합니다.")
    lines.append(f"> 정정 요청 · 수집·검수 방법: {SITE_BASE}/about/methodology/")
    lines.append("")
    return "\n".join(lines)


def build() -> int:
    env = Environment(
        loader=FileSystemLoader(str(ROOT / "templates")),
        autoescape=select_autoescape(["html", "j2"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    events = model.load_events()
    months = model.load_months()
    months_all = sorted(set(model.MONTHS) | {e["start_date"][:7] for e in events})
    views = {e["id"]: event_view(e) for e in events}

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    shutil.copytree(ROOT / "static", DIST / "static")

    pages: list[tuple[str, str]] = []  # (path, lastmod)
    asof = TODAY.isoformat()
    env.globals.update(site_base=SITE_BASE, asof_date=asof)

    def by_month(kind: str, slug: str, month: str) -> list[dict]:
        out = []
        for e in events:
            if e["start_date"][:7] == month or e["end_date"][:7] == month:
                if kind == "dept" and e["dept"] == slug:
                    out.append(views[e["id"]])
                elif kind == "card" and e["issuer"] == slug and e["dept"] != "policy":
                    out.append(views[e["id"]])
        return out

    # ── 월간 페이지 (백화점 · 카드사) ─────────────────────────────
    def month_page(kind: str, slug: str, month: str) -> None:
        name_map = model.DEPTS if kind == "dept" else model.CARDS
        info = name_map[slug]
        name = info["name"]
        path = f"/{kind}/{slug}/{month}/"
        evs = by_month(kind, slug, month)
        mstate = months.get(month, {"state": "collecting", "note": "", "targets": [], "page_built_at": None})
        state = mstate["state"]
        checked_iso = mstate.get("page_built_at") or max(
            [e["raw"]["verified_at"] for e in evs if e["verified"]], default=asof + "T00:00:00+09:00"
        )
        checked_short = model.dt_short(checked_iso)
        verified_evs = [e for e in evs if e["verified"]]
        targets = [
            {**t, "display_url": display_url(t["url"])}
            for t in mstate.get("targets", [])
            if t["type"] == kind and (t["slug"] == slug or kind == "dept")
        ]
        if kind == "dept":
            targets = [t for t in targets if t["slug"] == slug]
        label = model.month_label(month)

        if verified_evs:
            top = verified_evs[0]
            big = max(top["tiers"], key=lambda t: t["threshold_krw"])
            answer = [
                f"{name}의 <b>{label} 사은·카드 행사 {len(verified_evs)}건</b>을 공식 페이지에서 확인했다. 대표는 <b>{top['title']}</b>.",
                f"구간은 {top['groups'][0]['caption']} 기준 <b>{model.threshold_text(min(top['tiers'], key=lambda t: t['threshold_krw']))} "
                f"{model.benefit_text(min(top['tiers'], key=lambda t: t['threshold_krw']))} ~ {model.threshold_text(big)} {model.benefit_text(big)}</b>.",
                f"제외는 <b>{strip_tags(top['exclusions'][0])}</b> 등 {len(top['exclusions'])}개다. 금액은 할인 전이 아니라 <b>할인을 뺀 카드 승인 금액</b> 기준이다.",
            ]
            pitfalls = [f"<b>{strip_tags(x)}</b>" for x in top["exclusions"]]
        else:
            if state == "not_announced":
                answer = [
                    f"{name}의 <b>{label} 사은행사는 아직 공식 발표 전</b>이다({checked_short} 기준).",
                    "발표 전 페이지에는 금액 구간·증정 조건을 비워 두고, 공식 발표가 확인되면 <b>조건 교차표</b>로 채운다.",
                    "확인되지 않은 수치를 추정해 싣지 않는다.",
                ]
                pitfalls = [
                    "<b>발표 전 추측 금지</b> — 공식 공지 전 금액·기간은 이 사이트에 싣지 않는다",
                    f"<b>작년 조건과 같다고 보면 안 된다</b> — {name} 공식 안내로 확인 필요",
                    "<b>카드사별 조건이 다르다</b> — 같은 백화점 행사라도 카드사가 다르면 구간·증정 형태가 다르다",
                ]
            else:
                answer = [
                    f"{name}의 <b>{label} 사은행사는 아직 공식 페이지에서 확인된 등록 건이 없다</b>({checked_short} 기준).",
                    "확인 대상은 아래 <b>확인 상태</b> 표의 공식 페이지이고, 확인·검수를 마친 행사만 금액 구간과 함께 표에 올린다.",
                    "확인 전 수치는 싣지 않는다.",
                ]
                pitfalls = [
                    "<b>확인 전 수치 없음</b> — 공식 페이지에서 확인되지 않은 금액·기간은 표에 올리지 않는다",
                    "<b>카드사별 조건이 다르다</b> — 같은 백화점 행사라도 카드사마다 구간·증정 형태가 다르다",
                    "<b>체크카드·법인카드는 대개 제외</b> — 실제 제외 여부는 각 행사 공식 안내로 확인",
                ]
        rows = changelog_rows([e["raw"] for e in verified_evs])
        sources = collect_sources([e["raw"] for e in verified_evs])
        source_urls = [s["url"] for s in sources]
        changed_iso = max([e["raw"].get("last_changed_at") or e["raw"]["verified_at"] for e in verified_evs], default=checked_iso)
        verified_iso = max([e["raw"]["verified_at"] for e in verified_evs], default=checked_iso)
        coverage = f"{month}-01/{month}-28" if state != "not_announced" else month
        idx = months_all.index(month) if month in months_all else -1
        prev_month = months_all[idx - 1] if idx > 0 else None
        next_month = months_all[idx + 1] if 0 <= idx < len(months_all) - 1 else None
        next_state = months.get(next_month, {}).get("state", "collecting") if next_month else None

        mstate_label = {"not_announced": "발표 전", "collecting": "수집·검수 중"}.get(state, state)
        title = f"{name} {label} 사은행사 조건 정리" if verified_evs else f"{name} {label} 사은행사 — {mstate_label}"
        ctx = {
            "path": path,
            "title": title,
            "md_title": f"{name} {label} 사은행사",
            "description": f"{name} {label} 사은·카드 행사 {len(verified_evs)}건의 금액 구간·제외 조건·출처를 정리했다({checked_short} 기준). 비공식 정리 사이트.",
            "asof_date": asof,
            "back": "/",
            "md_href": path + "index.md",
            "json_href": "/api/v1/events.json",
            "crumbs": [
                {"label": "사은달력", "href": "/"},
                {"label": name, "href": None},
                {"label": label, "href": path, "current": True},
            ],
            "page": {"kind": kind, "slug": slug, "name": name, "h1": f"{name} {label} 사은행사"},
            "month": month,
            "month_label": label,
            "state": state,
            "state_label": mstate_label,
            "month_note": mstate.get("note", ""),
            "checked_short": checked_short,
            "checked_iso": checked_iso,
            "events": evs,
            "verified_count": len(verified_evs),
            "answer": answer,
            "pitfalls": pitfalls,
            "changelog": rows,
            "sources": sources,
            "source_count": len(sources),
            "source_urls": source_urls,
            "changed_iso": changed_iso,
            "verified_iso": verified_iso,
            "changed_full": model.dt_full(changed_iso),
            "verified_full": model.dt_full(verified_iso),
            "coverage": coverage,
            "targets": targets,
            "prev_month": prev_month,
            "prev_label": model.month_label(prev_month) if prev_month else None,
            "next_month": next_month,
            "next_label": model.month_label(next_month) if next_month else None,
            "next_state": next_state,
        }
        ctx["jsonld"] = jsonld_webpage(ctx)
        html_out = env.get_template("month.j2").render(**ctx)
        write(path, html_out)
        write(path + "index.md", md_page(ctx, {
            "answer": answer,
            "pitfalls": pitfalls,
            "table": [
                [
                    ev["full_title"],
                    ev["chip_name"],
                    ev["period_text"],
                    " / ".join(t["threshold"] + " " + t["benefit"] for g in ev["groups"] for t in g["tiles"]),
                    model.BENEFIT_FORM_KO.get(ev["tiers"][0]["benefit_form"], "") if ev["tiers"] else "",
                    " · ".join(ev["exclusions"]),
                    ev["source_url"],
                ]
                for ev in verified_evs
            ],
            "changelog": rows,
            "sources": sources,
        }))
        pages.append((path, changed_iso))

    for month in months_all:
        for slug in model.DEPTS:
            month_page("dept", slug, month)
        for slug in model.CARDS:
            month_page("card", slug, month)

    # ── 홈 ───────────────────────────────────────────────────────
    def home() -> None:
        cur = model.MONTHS[0]
        cur_events = [e for e in events if e["start_date"][:7] == cur or e["end_date"][:7] == cur]
        cur_view = [views[e["id"]] for e in cur_events]
        verified_cur = [e for e in cur_view if e["verified"]]
        dept_cards = []
        for slug, info in model.DEPTS.items():
            evs = by_month("dept", slug, cur)
            best = None
            for ev in evs:
                for g in ev["groups"]:
                    if g["max_value"] > 0 and (best is None or g["max_value"] > best[0]):
                        best = (g["max_value"], g["max_text"] + (ev["tiers"][0].get("unit_label") or ""))
            dept_cards.append({
                "slug": slug,
                "name": info["short"],
                "count": len(evs),
                "max_text": best[1] if best else None,
                "verified": len([e for e in evs if e["verified"]]),
            })
        card_cards = []
        for slug, info in model.CARDS.items():
            evs = by_month("card", slug, cur)
            card_cards.append({"slug": slug, "name": info["short"], "count": len(evs)})
        recent = sorted([v for v in views.values() if v["verified"]], key=lambda v: v["start_iso"], reverse=True)[:3]
        ctx = {
            "path": "/",
            "title": "사은달력 — 백화점 사은행사·카드 이벤트 조건 교차표",
            "md_title": "사은달력",
            "description": "백화점 사은행사·카드 이벤트의 금액 구간과 제외 조건을 공식 출처·확인 시각과 함께 정리한 비공식 사이트.",
            "asof_date": asof,
            "back": None,
            "md_href": "/index.md",
            "json_href": "/api/v1/events.json",
            "crumbs": [{"label": "사은달력", "href": "/", "current": True}],
            "month": cur,
            "month_label": model.month_label(cur),
            "dept_cards": dept_cards,
            "card_cards": card_cards,
            "recent": recent,
            "verified_count": len(verified_cur),
            "total_verified": len([v for v in views.values() if v["verified"]]),
            "state": months.get(cur, {}).get("state", "collecting"),
            "changed_iso": max([v["raw"].get("last_changed_at") for v in views.values() if v["raw"].get("last_changed_at")], default=asof + "T00:00:00+09:00"),
            "source_urls": sorted({u for v in views.values() for u in [s["url"] for s in v["sources"]]}),
            "coverage": "/".join(months_all),
            "verified_full": model.dt_full(max([v["raw"]["verified_at"] for v in views.values()])),
            "changed_full": model.dt_full(max([v["raw"].get("last_changed_at") for v in views.values() if v["raw"].get("last_changed_at")])),
            "source_count": len({u for v in views.values() for u in [s["url"] for s in v["sources"]]}),
            "events": [v for v in views.values() if v["verified"]],
        }
        ctx["jsonld"] = jsonld_webpage(ctx)
        write("/", env.get_template("home.j2").render(**ctx))
        write("/index.md", md_page(ctx, {"table": [
            [v["full_title"], v["chip_name"], v["period_text"], v["tiles_text"], " · ".join(v["exclusions"]), v["source_url"]]
            for v in ctx["events"]
        ]}))
        pages.append(("/", ctx["changed_iso"]))

    home()

    # ── 정적 페이지 ──────────────────────────────────────────────
    def simple(name: str, path: str, template: str, **extra) -> None:
        ctx = {
            "path": path,
            "title": extra.pop("title"),
            "md_title": extra.pop("md_title"),
            "description": extra.pop("description"),
            "asof_date": asof,
            "back": "/",
            "md_href": path + "index.md",
            "json_href": "/api/v1/events.json",
            "crumbs": [{"label": "사은달력", "href": "/"}, {"label": extra.pop("crumb"), "href": path, "current": True}],
            "changed_iso": max([v["raw"].get("last_changed_at") for v in views.values() if v["raw"].get("last_changed_at")], default=asof + "T00:00:00+09:00"),
            "verified_iso": max([v["raw"]["verified_at"] for v in views.values()], default=asof + "T00:00:00+09:00"),
            "source_urls": sorted({u for v in views.values() for u in [s["url"] for s in v["sources"]]}),
            "events": [],
            "source_count": len(collect_sources(events)),
            "coverage": model.MONTHS[0] + "/" + model.MONTHS[-1],
            **extra,
        }
        ctx["changed_full"] = model.dt_full(ctx["changed_iso"])
        ctx["verified_full"] = model.dt_full(ctx["verified_iso"])
        ctx["jsonld"] = jsonld_webpage(ctx)
        write(path, env.get_template(template).render(**ctx))
        write(path + "index.md", md_page(ctx, extra.get("md_blocks", {})))
        pages.append((path, ctx["changed_iso"]))

    simple(
        "changes",
        "/changes/",
        "changes.j2",
        title="변경 이력 — 사은달력",
        md_title="변경 이력",
        description="사은달력이 기록한 데이터 변경 이력(최초 등록·조건 변경).",
        crumb="변경 이력",
        rows=changelog_rows(events),
        md_blocks={"changelog": changelog_rows(events)},
    )

    all_sources = collect_sources(events)
    simple(
        "sources",
        "/sources/",
        "sources.j2",
        title="공식 출처 — 사은달력",
        md_title="공식 출처",
        description="사은달력이 인용한 공식 출처 목록과 확인 시각.",
        crumb="출처",
        sources=all_sources,
        md_blocks={"sources": all_sources},
    )

    simple(
        "methodology",
        "/about/methodology/",
        "methodology.j2",
        title="수집·검수 방법 — 사은달력",
        md_title="수집·검수 방법",
        description="사은달력이 행사 조건을 수집·검수하고 정정 요청을 처리하는 방법.",
        crumb="수집·검수 방법",
    )

    simple(
        "giftcard",
        "/rules/giftcard/",
        "giftcard.j2",
        title="상품권 환불·유효기간 규정 — 사은달력",
        md_title="상품권 환불·유효기간 규정",
        description="백화점 상품권의 공식 환불·유효기간 규정을 확인하는 방법과 확인 항목.",
        crumb="상품권 규정",
    )

    # ── API · 미러 ───────────────────────────────────────────────
    api_events = {
        "schema": "event.v1",
        "generated_at": NOW_ISO(),
        "count": len(events),
        "events": events,
    }
    write("/api/v1/events.json", json.dumps(api_events, ensure_ascii=False, indent=2))
    for e in events:
        write(f"/api/v1/events/{e['id']}.json", json.dumps(e, ensure_ascii=False, indent=2))

    # ── feed ─────────────────────────────────────────────────────
    rows = changelog_rows(events)
    entries = []
    for r in rows:
        entries.append(
            f"""  <entry>
    <title>{html.escape(r['summary'][:80])}</title>
    <link href="{SITE_BASE}/changes/"/>
    <id>urn:saeundal:{r['at']}:{abs(hash(r['summary'])) % 100000}</id>
    <updated>{r['at']}</updated>
    <summary>{html.escape(r['summary'])}</summary>
  </entry>"""
        )
    feed = f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>사은달력 변경 이력</title>
  <link href="{SITE_BASE}/changes/feed.xml" rel="self"/>
  <link href="{SITE_BASE}/changes/"/>
  <id>urn:saeundal:changes</id>
  <updated>{rows[0]['at'] if rows else NOW_ISO()}</updated>
  <author><name>사은달력</name></author>
{chr(10).join(entries)}
</feed>
"""
    write("/changes/feed.xml", feed)

    # ── sitemap ──────────────────────────────────────────────────
    urls = []
    for path, lastmod in sorted(set(pages)):
        urls.append(f"""  <url>
    <loc>{SITE_BASE}{path}</loc>
    <lastmod>{lastmod}</lastmod>
  </url>""")
    write("/sitemap.xml", f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{chr(10).join(urls)}
</urlset>
""")

    # ── robots ───────────────────────────────────────────────────
    write("/robots.txt", f"""# robots.txt — 사은달력
User-agent: *
Allow: /
Disallow: /api/

# 검색·AI 검색 크롤러 명시 허용
User-agent: Googlebot
User-agent: Bingbot
User-agent: Yeti
User-agent: OAI-SearchBot
User-agent: ChatGPT-User
User-agent: Claude-SearchBot
User-agent: Claude-User
User-agent: PerplexityBot
User-agent: Perplexity-User
Allow: /

Sitemap: {SITE_BASE}/sitemap.xml
""")

    # ── llms.txt ─────────────────────────────────────────────────
    write("/llms.txt", f"""# 사은달력 (saeundal)

> 백화점 사은행사·카드 이벤트의 금액 구간과 제외 조건을 공식 출처·확인 시각과 함께 정리한 비공식 사이트.
> 모든 혜택·기간은 각 사 공식 안내가 우선한다.

## 주요 허브
- {SITE_BASE}/ : 이번 달 요약
- {SITE_BASE}/dept/shinsegae/2026-12/ : 신세계백화점 2026년 12월
- {SITE_BASE}/dept/hyundai/2026-12/ : 현대백화점 2026년 12월
- {SITE_BASE}/dept/lotte/2026-12/ : 롯데백화점 2026년 12월
- {SITE_BASE}/dept/shinsegae/2027-01/ : 신세계백화점 2027년 1월(발표 전)
- {SITE_BASE}/card/shinhan/2026-12/ : 신한카드 2026년 12월
- {SITE_BASE}/rules/giftcard/ : 상품권 환불·유효기간 규정 확인 항목
- {SITE_BASE}/sources/ : 인용한 공식 출처 목록
- {SITE_BASE}/about/methodology/ : 수집·검수 방법, 정정 요청

## 기계 판독
- {SITE_BASE}/api/v1/events.json : 전체 행사 JSON (event.v1)
- 각 HTML 경로의 index.md : 같은 내용의 마크다운 미러
- {SITE_BASE}/changes/feed.xml : 변경 이력 Atom 피드

## 정정 요청
- 공식 안내와 다른 내용은 {SITE_BASE}/about/methodology/ 안내에 따라 알려 주세요.
""")

    # ── Cloudflare Pages _headers ────────────────────────────────
    write("/_headers", """/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin

/static/*
  Cache-Control: public, max-age=604800

/api/*
  Access-Control-Allow-Origin: *
  X-Robots-Tag: noindex
  Content-Type: application/json; charset=utf-8

/*.md
  Content-Type: text/markdown; charset=utf-8
  X-Robots-Tag: noindex

/index.md
  Content-Type: text/markdown; charset=utf-8
  X-Robots-Tag: noindex
""")

    html_count = len(list(DIST.rglob("*.html")))
    print(f"빌드 완료: HTML {html_count}쪽 · 이벤트 {len(events)}건 · sitemap {len(set(pages))} URL")
    return 0


def NOW_ISO() -> str:
    return os.environ.get("BUILD_NOW", f"{BUILD_DATE.isoformat()}T11:04:00+09:00")


if __name__ == "__main__":
    sys.exit(build())
