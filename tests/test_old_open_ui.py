"""이전 요청 목록에서 한 줄을 펼치면 그 묶음 맨 위로 가고, 단독 대화도 한 줄로 접히는지 확인해요.
실행: python3 tests/test_old_open_ui.py [office.html 경로]   (python3 -I 는 playwright 를 못 찾아요)
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "payload/office.html"
html = source.read_text()
BASE = 1700000000
jobs, msgs, n = [], [], 100
for i in range(1, 13):
    jobs.append({"id": i, "text": f"요청 {i}", "status": "done", "started_at": BASE + i * 1000, "finished_at": BASE + i * 1000 + 50})
    msgs.append({"id": n, "job": i, "from": "user", "to": "all", "kind": "request", "text": f"질문 {i}", "ts": BASE + i * 1000}); n += 1
    msgs.append({"id": n, "job": i, "from": "claude", "to": "user", "kind": "report", "text": "긴 답변\n\n" + "\n\n".join(f"문단 {k}" for k in range(25)), "ts": BASE + i * 1000 + 40}); n += 1
    if i in (3, 6):   # 요청 사이의 단독 대화: 질문 하나 + 답 하나 + 에이전트끼리 메시지
        for k, (f, t, text) in enumerate((("user", "codex", f"직접 질문 {i}"), ("codex", "user", f"직접 답 {i}"), ("codex", "claude", f"전달 {i}"))):
            msgs.append({"id": n, "job": None, "from": f, "to": t, "kind": "msg", "text": text, "ts": BASE + i * 1000 + 100 + k}); n += 1
reply = {"rev": 1, "session": "s", "root": "/repo", "version": "test", "sessions": [], "agents": {}, "jobs": jobs, "msgs": msgs,
         "tasks": [], "features": {}, "update": {}}
results = []
with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in (1400, 390):
        page = browser.new_page(viewport={"width": width, "height": 860})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("http://office.test/**", lambda r: r.fulfill(body=html, content_type="text/html"))
        page.route("**/api/state*", lambda r: r.fulfill(json=reply))
        page.route("**/api", lambda r: r.fulfill(json={}))
        page.goto("http://office.test/")
        page.wait_for_function("document.querySelector('details.fold[data-k=old]')", timeout=15000)
        page.evaluate("clearInterval(refreshTimer)")
        page.click("details.fold[data-k=old] > summary")
        page.wait_for_selector(".oldrow")
        r = {"width": width}
        r["chatRows"] = page.locator(".oldchat").count()           # 질문 2개 → 묶음 2개
        r["chatInlineMsgs"] = page.locator(".oldlist > .msg").count()  # 접힌 상태에선 본문이 안 보여야 해요
        page.evaluate("document.querySelector('#tlsec').scrollTop = document.querySelector('#tlsec').scrollHeight")
        # 요청 한 줄 펼치기 → 그 묶음 맨 위가 화면 위쪽
        page.click('.oldrow[data-old="5"]')
        page.wait_for_selector('.oldopen[data-old="5"]')
        page.wait_for_timeout(100)
        r["topGap"] = page.evaluate("document.querySelector('.oldopen[data-old=\"5\"]').getBoundingClientRect().top - document.querySelector('#tlsec').getBoundingClientRect().top")
        # 단독 대화 펼치기 → 묶음 맨 위, 접기 버튼, 3건 모두 보임
        key = page.eval_on_selector(".oldchat", "e => e.dataset.old")
        page.evaluate("document.querySelector('#tlsec').scrollTop = document.querySelector('#tlsec').scrollHeight")
        page.click(f'.oldchat[data-old="{key}"]')
        page.wait_for_selector(f'.oldopen[data-old="{key}"] .oldclose')
        page.wait_for_timeout(100)
        r["chatTopGap"] = page.evaluate(f"document.querySelector('.oldopen[data-old=\"{key}\"]').getBoundingClientRect().top - document.querySelector('#tlsec').getBoundingClientRect().top")
        r["chatMsgs"] = page.locator(f'.oldopen[data-old="{key}"] .msg').count()
        r["collapseAll"] = page.locator(".oldcollapse").count()    # 2건 펼침 → 모두 접기
        page.click(f'.oldopen[data-old="{key}"] .oldclose')
        page.wait_for_selector(f'.oldchat[data-old="{key}"]')
        r["chatCollapsed"] = page.locator(f'.oldopen[data-old="{key}"]').count() == 0
        page.click('.oldrow[data-old="4"]')
        page.wait_for_selector(".oldcollapse")
        page.click(".oldcollapse")
        page.wait_for_function("document.querySelectorAll('.oldopen').length === 0")
        r["afterAll"] = page.evaluate("expandedOld.size")
        r["errors"] = errors
        r["ok"] = (r["chatRows"] == 2 and r["chatInlineMsgs"] == 0 and -2 <= r["topGap"] <= 40 and -2 <= r["chatTopGap"] <= 40
                   and r["chatMsgs"] == 3 and r["chatCollapsed"] and r["afterAll"] == 0 and not errors)
        results.append(r)
        page.close()
    browser.close()
for r in results:
    print(r)
assert all(r["ok"] for r in results), "실패"
print("통과")
