"""390px 렌더 검증 + 스크린샷 (로컬 빌드 dist/ 대상).

사용: .venv/bin/python tools/shoot.py [출력디렉토리]
"""
import json
import os
import pathlib
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/debs/root/usr/lib/x86_64-linux-gnu:/workspace/debs/root/lib/x86_64-linux-gnu")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("/workspace/downloads")
OUT.mkdir(parents=True, exist_ok=True)

CHECK_JS = """
() => {
  const vw = window.innerWidth;
  const doc = document.documentElement;
  const out = [];
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (r.right > vw + 0.5 || r.left < -0.5) {
      out.push({tag: el.tagName, cls: (el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className) || '',
                left: Math.round(r.left * 10) / 10, right: Math.round(r.right * 10) / 10, txt: (el.textContent || '').trim().slice(0, 30)});
    }
  }
  return {
    innerWidth: vw,
    docScrollWidth: doc.scrollWidth,
    bodyScrollWidth: document.body.scrollWidth,
    docScrollHeight: doc.scrollHeight,
    overflowCount: out.length,
    overflow: out.slice(0, 20),
    scripts: document.querySelectorAll('script:not([type="application/ld+json"])').length,
    ld: document.querySelectorAll('script[type="application/ld+json"]').length,
    font: document.fonts.check('14px "Pretendard Variable"') || document.fonts.check('14px Pretendard'),
    fontStatus: document.fonts.status,
  };
}
"""

PAGES = [
    ("home", "/"),
    ("dept_verified", "/dept/shinsegae/2026-02/"),
    ("dept_collecting", "/dept/shinsegae/2026-12/"),
    ("dept_not_announced", "/dept/shinsegae/2027-01/"),
]


def exe_path() -> str:
    cand = sorted((pathlib.Path.home() / ".cache/ms-playwright").glob("chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"))
    if not cand:
        raise SystemExit("chromium headless shell을 찾을 수 없습니다")
    return str(cand[-1])


def main() -> int:
    handler = partial(SimpleHTTPRequestHandler, directory=str(DIST))
    server = ThreadingHTTPServer(("127.0.0.1", 8765), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    report = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe_path(), args=["--no-sandbox", "--font-render-hinting=none"])
        page = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        for name, path in PAGES:
            page.goto("http://127.0.0.1:8765" + path, wait_until="load")
            page.wait_for_timeout(900)
            info = page.evaluate(CHECK_JS)
            report[name] = info
            page.screenshot(path=str(OUT / f"saeundal_pr1_{name}.png"))
        # 상세 페이지 교차표~출처 구간 크롭
        page.goto("http://127.0.0.1:8765/dept/shinsegae/2026-02/", wait_until="load")
        page.wait_for_timeout(600)
        box = page.evaluate("""() => { const a = document.querySelector('#tiers'), b = document.querySelector('.monthnav'); if(!a||!b) return null;
            const ra=a.getBoundingClientRect(), rb=b.getBoundingClientRect();
            return {y: ra.top + window.scrollY - 6, h: rb.bottom + window.scrollY - ra.top + 12}; }""")
        if box:
            page.screenshot(path=str(OUT / "saeundal_pr1_dept_table.png"), full_page=True,
                            clip={"x": 0, "y": box["y"], "width": 390, "height": min(box["h"], 2400)})
            report["dept_table_clip"] = box
        browser.close()
    server.shutdown()
    print(json.dumps(report, ensure_ascii=False, indent=1))
    (OUT / "saeundal_pr1_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
