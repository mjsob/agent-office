"""업데이트 직후 '업데이트했어요' 알림을 닫으면 새로고침해도 다시 안 뜨는지 확인해요.
실행: python3 tests/test_update_applied_notice_ui.py [office.html 경로]
서버 응답은 시험 자료로 바꿔요."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "payload/office.html"
html = source.read_text()


def reply(review_id, state="applied"):
    return {"rev": 1, "session": "s", "root": "/repo", "version": "0.12.0", "sessions": [], "agents": {}, "jobs": [],
            "msgs": [], "tasks": [], "features": {},
            "update": {"current": "0.12.0", "latest": "0.12.0", "available": False, "installable": True, "state": state,
                       "review": {"id": review_id, "state": state, "can_restore": True, "message": "업데이트했어요"}}}


with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1200, "height": 900})   # 같은 저장소를 쓰는 한 브라우저
    current = {"data": reply("r1")}
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("http://office.test/**", lambda r: r.fulfill(body=html, content_type="text/html"))
    page.route("**/api/state*", lambda r: r.fulfill(json=current["data"]))
    page.route("**/api", lambda r: r.fulfill(json={}))

    def shown():
        page.wait_for_function("document.querySelector('#updateTitle')")
        page.wait_for_timeout(400)
        return page.evaluate("!document.querySelector('#updateNotice').hidden")

    page.goto("http://office.test/")
    assert shown(), "업데이트 직후엔 알림이 떠야 해요"
    assert page.inner_text("#updateTitle") == "업데이트했어요"
    page.click("#updateClose")
    assert not shown(), "닫으면 사라져야 해요"
    page.reload()
    assert not shown(), "새로고침해도 다시 뜨면 안 돼요"
    # 버전 버튼을 누르면 되돌리기가 있는 패널이 열려요
    page.click("#version")
    assert page.evaluate("!document.querySelector('#updateNotice').hidden"), "버전 버튼으로는 열려야 해요"
    # 새 점검 기록(다음 업데이트 직후)은 다시 떠요
    current["data"] = reply("r2")
    page.reload()
    assert shown(), "새 업데이트 기록은 다시 떠야 해요"
    # 진행 중 점검은 닫은 기록과 무관하게 계속 떠요
    page.click("#updateClose")
    current["data"] = reply("r3", "conflict")
    page.reload()
    assert shown(), "겹침 선택 같은 진행 중 점검은 떠야 해요"
    assert not errors, errors
    print("PASS 업데이트했어요 알림 1회 닫기 유지")
    browser.close()
