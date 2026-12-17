"""event.v1 스키마·규칙 검증.

검증 실패는 빌드를 막는다(CI). 규칙 위반 메시지에는 event id와 필드를 남긴다.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from . import model

ROOT = model.ROOT
SCHEMA_PATH = ROOT / "schema" / "event.v1.json"


def schema_errors(events: list[dict]) -> list[str]:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = []
    for event in events:
        for err in sorted(validator.iter_errors(event), key=lambda e: list(e.path)):
            where = "/".join(str(p) for p in err.path) or "(root)"
            errors.append(f"[{event.get('id', '?')}] {where}: {err.message}")
    return errors


def rule_errors(events: list[dict]) -> list[str]:
    errors = []
    seen = set()
    for e in events:
        eid = e["id"]
        if eid in seen:
            errors.append(f"[{eid}] id 중복")
        seen.add(eid)

        start = date.fromisoformat(e["start_date"])
        end = date.fromisoformat(e["end_date"])
        if start > end:
            errors.append(f"[{eid}] start_date가 end_date보다 늦음")

        for sp in e.get("sub_periods", []):
            s, t = date.fromisoformat(sp["start"]), date.fromisoformat(sp["end"])
            if s > t:
                errors.append(f"[{eid}] sub_period {sp['id']} 기간 역전")
            if s < start or t > end:
                errors.append(f"[{eid}] sub_period {sp['id']}가 전체 기간을 벗어남")

        group_ids = {g["id"] for g in e.get("branch_groups", [])}
        periods = {sp["id"] for sp in e.get("sub_periods", [])}

        # 구간 단조 증가
        by_group: dict[tuple, list[dict]] = {}
        for t in e["tiers"]:
            by_group.setdefault((t.get("branch_group"), t.get("sub_period")), []).append(t)
            if t.get("branch_group") and t["branch_group"] not in group_ids:
                errors.append(f"[{eid}] tier {t['rule_id']}의 branch_group '{t['branch_group']}' 정의 없음")
            if t.get("sub_period") and t["sub_period"] not in periods:
                errors.append(f"[{eid}] tier {t['rule_id']}의 sub_period '{t['sub_period']}' 정의 없음")
            upper = t.get("upper_krw")
            if upper is not None and upper <= t["threshold_krw"]:
                errors.append(f"[{eid}] tier {t['rule_id']} upper_krw가 threshold 이하")
            if t["benefit_form"] == "point" and t.get("value_krw") is not None and not t.get("unit_label"):
                errors.append(f"[{eid}] tier {t['rule_id']} 포인트인데 unit_label 없음")
            if t.get("value_krw") is None and t.get("rate_pct") is None and t["benefit_form"] not in ("gift_item", "installment", "coupon"):
                errors.append(f"[{eid}] tier {t['rule_id']} 혜택 값(value_krw/rate_pct) 없음")

        for key, tiers in by_group.items():
            tiers.sort(key=lambda t: t["threshold_krw"])
            for prev, cur in zip(tiers, tiers[1:]):
                if cur["threshold_krw"] <= prev["threshold_krw"]:
                    errors.append(f"[{eid}] 구간이 단조 증가하지 않음: {prev['rule_id']} → {cur['rule_id']}")
                if prev.get("upper_krw") is not None and prev["upper_krw"] >= cur["threshold_krw"]:
                    errors.append(f"[{eid}] 구간 겹침: {prev['rule_id']} → {cur['rule_id']}")

        if not e["source_url"].startswith(("http://", "https://")):
            errors.append(f"[{eid}] source_url이 http(s)가 아님")
        for s in e["sources"]:
            if not s["url"].startswith(("http://", "https://")):
                errors.append(f"[{eid}] source url 형식 오류: {s['url']}")

        if e["verification_state"] == "verified" and not e["sources"]:
            errors.append(f"[{eid}] verified인데 sources 없음")
        if e["verification_state"] == "verified" and len(e["evidence"]) < 10:
            errors.append(f"[{eid}] verified인데 evidence 부족")

        changed = e.get("last_changed_at") or e["verified_at"]
        if datetime.fromisoformat(changed) > datetime.fromisoformat(e["verified_at"]):
            errors.append(f"[{eid}] last_changed_at이 verified_at보다 나중")

        if e["data_kind"] == "placeholder":
            if e["verification_state"] == "verified":
                errors.append(f"[{eid}] placeholder인데 verification_state=verified")
            if any(t.get("value_krw") for t in e["tiers"]):
                errors.append(f"[{eid}] placeholder인데 금액 구간에 값이 있음")

        if e["dept"] == "shinsegae" and not (start.year == 2026 and start.month in (2, 8, 12)):
            pass  # 월별 페이지 매핑은 build에서 처리 (경고 없음)

    return errors


def main() -> int:
    events = model.load_events()
    if not events:
        print("이벤트 데이터가 없습니다: data/events/*.json")
        return 1
    errors = schema_errors(events) + rule_errors(events)
    if errors:
        print(f"검증 실패 {len(errors)}건")
        for e in errors:
            print(" -", e)
        return 1
    verified = sum(1 for e in events if e["data_kind"] == "verified")
    print(f"검증 통과: 이벤트 {len(events)}건 (실측 {verified} · 자리표시자 {len(events) - verified})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
