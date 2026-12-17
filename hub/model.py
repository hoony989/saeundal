"""사은달력 데이터 로더·포매터 (event.v1, month 상태)."""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

DEPTS = {
    "shinsegae": {"name": "신세계백화점", "short": "신세계", "site": "https://www.shinsegae.com"},
    "hyundai": {"name": "현대백화점", "short": "현대", "site": "https://www.ehyundai.com"},
    "lotte": {"name": "롯데백화점", "short": "롯데", "site": "https://www.lotteshopping.com"},
}

CARDS = {
    "shinhan": {"name": "신한카드", "short": "신한", "chip": "sh", "site": "https://www.shinhancard.com"},
    "hyundai": {"name": "현대카드", "short": "현대", "chip": "hy", "site": "https://www.hyundaicard.com"},
    "samsung": {"name": "삼성카드", "short": "삼성", "chip": "ss", "site": "https://www.samsungcard.com"},
    "kb": {"name": "KB국민카드", "short": "KB국민", "chip": "kb", "site": "https://www.kbcard.com"},
    "lotte": {"name": "롯데카드", "short": "롯데", "chip": "lt", "site": "https://www.lottecard.co.kr"},
    "hana": {"name": "하나카드", "short": "하나", "chip": "hn", "site": "https://www.hanacard.co.kr"},
}

MONTHS = ["2026-12", "2027-01"]

BENEFIT_FORM_KO = {
    "paper_gift_card": "지류 상품권",
    "mobile_gift_card": "모바일상품권",
    "point": "포인트",
    "cashback": "캐시백",
    "billing_discount": "청구할인",
    "coupon": "쿠폰",
    "installment": "무이자 할부",
    "gift_item": "사은품",
}


def load_events() -> list[dict]:
    files = sorted((DATA / "events").glob("*.json"))
    events = [json.loads(p.read_text(encoding="utf-8")) for p in files]
    events.sort(key=lambda e: (e["start_date"], e["id"]))
    return events


def load_months() -> dict[str, dict]:
    out = {}
    for p in sorted((DATA / "months").glob("*.json")):
        m = json.loads(p.read_text(encoding="utf-8"))
        out[m["month"]] = m
    return out


def parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value)


def dt_full(value: str) -> str:
    d = parse_dt(value)
    return d.strftime("%Y-%m-%d %H:%M")


def dt_short(value: str) -> str:
    d = parse_dt(value)
    return d.strftime("%m-%d %H:%M")


def d_iso(value: str) -> str:
    return value


def d_short(value: str) -> str:
    """2026-02-19 → 2/19"""
    d = date.fromisoformat(value)
    return f"{d.month}/{d.day}"


def d_kr(value: str) -> str:
    d = date.fromisoformat(value)
    return f"{d.year}년 {d.month}월 {d.day}일"


def month_label(month: str) -> str:
    y, m = month.split("-")
    return f"{y}년 {int(m)}월"


def man(value: int | None) -> str:
    if value is None:
        return "-"
    if value >= 10000 and value % 10000 == 0:
        return f"{value // 10000:,}만"
    if value >= 10000:
        return f"{value / 10000:,.1f}만"
    return f"{value:,}"


def won(value: int | None) -> str:
    if value is None:
        return "-"
    return f"{man(value)} 원"


def benefit_text(tier: dict) -> str:
    form = tier["benefit_form"]
    if tier.get("rate_pct") is not None:
        return f"{tier['rate_pct']:g}%"
    value = tier.get("value_krw")
    unit = tier.get("unit_label")
    if form == "point":
        return f"{man(value)}{unit or 'P'}"
    if form == "cashback":
        return f"{man(value)} 원 캐시백"
    if form in ("paper_gift_card", "mobile_gift_card"):
        return f"상품권 {man(value)} 원"
    if form == "billing_discount":
        return f"{man(value)} 원 청구할인"
    if form == "coupon":
        return f"{man(value)} 원 할인쿠폰"
    if form == "gift_item":
        return "사은품 증정"
    return man(value)


def threshold_text(tier: dict) -> str:
    return f"{man(tier['threshold_krw'])}↑"


def tier_groups(event: dict) -> list[dict]:
    """같은 (branch_group, sub_period, 기준·범위)의 구간을 한 카드로 묶는다."""
    groups: dict[tuple, dict] = {}
    for t in event["tiers"]:
        key = (t.get("branch_group"), t.get("sub_period"), t["basis"], t.get("scope"))
        g = groups.setdefault(key, {"key": key, "tiers": [], "branch_group": t.get("branch_group"), "sub_period": t.get("sub_period")})
        g["tiers"].append(t)
    out = list(groups.values())
    for g in out:
        g["tiers"].sort(key=lambda t: t["threshold_krw"])
        g["max_benefit"] = max((t.get("value_krw") or 0) for t in g["tiers"])
    return out


def branch_group_branches(event: dict, group_id: str | None) -> list[str]:
    if not group_id:
        return []
    for g in event.get("branch_groups", []):
        if g["id"] == group_id:
            return g["branches"]
    return []


def status_of(event: dict, today: date) -> str:
    if event["status"] in ("ended", "cancelled"):
        return event["status"]
    start = date.fromisoformat(event["start_date"])
    end = date.fromisoformat(event["end_date"])
    if today < start:
        return "upcoming"
    if today > end:
        return "ended"
    return "active"


def status_chip(event: dict, today: date) -> dict:
    st = status_of(event, today)
    start = date.fromisoformat(event["start_date"])
    end = date.fromisoformat(event["end_date"])
    if st == "upcoming":
        d = (start - today).days
        return {"cls": "up", "label": f"예정 D-{d}"}
    if st == "active":
        d = (end - today).days
        if d <= 3:
            return {"cls": "soon", "label": f"이번 주 마감 D-{d}" if d > 0 else "오늘 마감"}
        return {"cls": "on", "label": "진행 중"}
    if st == "cancelled":
        return {"cls": "cancel", "label": "취소"}
    return {"cls": "end", "label": "종료"}


def issuer_chip(issuer: str) -> tuple[str, str]:
    """(css class, 표기명)"""
    if issuer in CARDS:
        return CARDS[issuer]["chip"], CARDS[issuer]["short"]
    if issuer in DEPTS:
        return "simple", DEPTS[issuer]["short"]
    return "simple", issuer


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", value.lower()).strip("-")
