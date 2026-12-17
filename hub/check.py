"""빌드 산출물 검사: 내부 링크·HTML 구조·JSON-LD·미러·페이지 수."""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote

from . import model

DIST = model.ROOT / "dist"
MIN_PAGES = 15


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.scripts: list[tuple[str, str]] = []  # (type, src)
        self.canonical: str | None = None
        self.title = ""
        self.description: str | None = None
        self.jsonld: list[str] = []
        self._in_title = False
        self._in_ld = False
        self._buf: list[str] = []
        self.h1 = 0
        self.tables: list[str] = []
        self._in_table = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "link" and a.get("href"):
            self.links.append(a["href"])
            if a.get("rel") == "canonical":
                self.canonical = a["href"]
        elif tag == "script":
            self.scripts.append((a.get("type", ""), a.get("src", "")))
            if a.get("type") == "application/ld+json":
                self._in_ld = True
                self._buf = []
        elif tag == "title":
            self._in_title = True
        elif tag == "meta" and a.get("name") == "description":
            self.description = a.get("content")
        elif tag == "h1":
            self.h1 += 1
        elif tag == "table":
            self._in_table = True
            self.tables.append(a.get("class", ""))

    def handle_endtag(self, tag):
        if tag == "script" and self._in_ld:
            self.jsonld.append("".join(self._buf))
            self._in_ld = False
        elif tag == "title":
            self._in_title = False
        elif tag == "table":
            self._in_table = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_ld:
            self._buf.append(data)


def resolve(href: str) -> Path | None:
    if href.startswith(("#", "mailto:", "tel:", "javascript:")):
        return None
    parsed = urlparse(href)
    if parsed.scheme in ("http", "https"):
        return None
    path = unquote(parsed.path)
    if not path.startswith("/"):
        return None
    target = DIST / path.lstrip("/")
    if path.endswith("/") or target.is_dir():
        target = target / "index.html"
    return target


def main() -> int:
    if not DIST.exists():
        print("dist/가 없습니다. 먼저 python -m hub.build")
        return 1

    pages = sorted(DIST.rglob("*.html"))
    errors: list[str] = []
    if len(pages) < MIN_PAGES:
        errors.append(f"페이지 수 부족: {len(pages)} < {MIN_PAGES}")

    script_total = 0
    ld_total = 0
    for page in pages:
        rel = "/" + str(page.relative_to(DIST))
        text = page.read_text(encoding="utf-8")
        p = PageParser()
        p.feed(text)

        if "<html" not in text or "</html>" not in text:
            errors.append(f"{rel}: html 문서 구조 아님")
        if p.h1 != 1:
            errors.append(f"{rel}: h1이 {p.h1}개")
        if not p.canonical:
            errors.append(f"{rel}: canonical 없음")
        if not p.description:
            errors.append(f"{rel}: meta description 없음")
        for i, blob in enumerate(p.jsonld):
            ld_total += 1
            try:
                data = json.loads(blob)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: JSON-LD 파싱 실패 ({exc})")
                continue
            if "@context" not in data or "@graph" not in data:
                errors.append(f"{rel}: JSON-LD에 @context/@graph 없음")
        for stype, src in p.scripts:
            if stype == "application/ld+json":
                continue
            script_total += 1
            errors.append(f"{rel}: JS 발견(JS 0 원칙 위반) {src or 'inline'}")

        for href in p.links:
            target = resolve(href)
            if target is None:
                continue
            if not target.exists():
                errors.append(f"{rel}: 깨진 내부 링크 {href}")

        # 마크다운 미러
        if page.name == "index.html":
            mirror = page.with_name("index.md")
            if not mirror.exists():
                errors.append(f"{rel}: index.md 미러 없음")

    # sitemap
    sitemap = DIST / "sitemap.xml"
    if not sitemap.exists():
        errors.append("sitemap.xml 없음")
    else:
        locs = re.findall(r"<loc>([^<]+)</loc>", sitemap.read_text(encoding="utf-8"))
        if not locs:
            errors.append("sitemap에 URL 없음")
        for loc in locs:
            path = urlparse(loc).path
            target = DIST / path.lstrip("/")
            if path.endswith("/"):
                target = target / "index.html"
            if not target.exists():
                errors.append(f"sitemap URL이 파일로 없음: {loc}")
        if not re.search(r"<lastmod>", sitemap.read_text(encoding="utf-8")):
            errors.append("sitemap에 lastmod 없음")

    for name in ("robots.txt", "llms.txt", "_headers", "changes/feed.xml", "api/v1/events.json"):
        if not (DIST / name).exists():
            errors.append(f"{name} 없음")

    robots = (DIST / "robots.txt").read_text(encoding="utf-8") if (DIST / "robots.txt").exists() else ""
    for bot in ("Googlebot", "Bingbot", "Yeti", "OAI-SearchBot", "Claude-SearchBot", "PerplexityBot"):
        if bot not in robots:
            errors.append(f"robots.txt에 {bot} 허용 없음")

    feed = (DIST / "changes/feed.xml").read_text(encoding="utf-8") if (DIST / "changes/feed.xml").exists() else ""
    if "<feed" not in feed:
        errors.append("changes/feed.xml이 Atom 피드가 아님")

    if errors:
        print(f"검사 실패 {len(errors)}건")
        for e in errors:
            print(" -", e)
        return 1

    print(f"검사 통과: HTML {len(pages)}쪽 · 내부 링크 깨짐 0 · JSON-LD {ld_total}개 · JS {script_total}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
