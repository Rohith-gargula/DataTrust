"""Optional actual-browser tests. Install playwright/Chromium; set CHROMIUM_PATH if necessary."""
import os,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp,sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
    page=browser.new_page(viewport={"width":1440,"height":1200},device_scale_factor=1,accept_downloads=True)
    errors=[];page.on("pageerror",lambda e: errors.append(str(e)))
    page.goto((ROOT/"dashboard.html").as_uri())
    assert page.locator("#results tr").count()==12
    assert page.locator("#k-detected").inner_text()=="10 / 10"
    assert page.locator("#k-published").inner_text()=="924"
    # Show incident evidence for one blocked run, then review scenario with distribution drift.
    page.select_option("#dataset","ecb_fx");page.select_option("#status","BLOCKED")
    assert page.locator("#results tr").count()==5
    page.get_by_role("button",name="ECB exchange rates").first.click()
    assert page.locator("#incidents .incident").count()>=1
    page.click("#reset")
    page.select_option("#dataset","ecb_fx");page.select_option("#status","REVIEW")
    assert page.locator("#results tr").count()==1
    assert page.locator("#detail-title").inner_text()=="Distribution shift"
    assert "median shift" in page.locator("#incidents").inner_text()
    with page.expect_download() as di:page.click("#download")
    out=Path(tmp)/"incidents.csv";di.value.save_as(str(out))
    assert len(out.read_text().splitlines())==2
    page.click("#reset")
    page.select_option("#kind","real")
    assert page.locator("#results tr").count()==2
    assert page.locator("#incidents .goodnote").count()==1
    page.click("#reset")
    page.select_option("#status","BLOCKED")
    page.locator("#results tr button").first.click()
    page.click("#reset")
    # Capture an informative incident selection while preserving all overview rows.
    page.locator("#results tr button[data-key='ecb_fx:stale_period']").click()
    if os.getenv("SAVE_PREVIEW")=="1":page.screenshot(path=str(ROOT/"docs"/"dashboard-preview.png"),full_page=True)
    page.set_viewport_size({"width":390,"height":844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    if os.getenv("SAVE_PREVIEW")=="1":page.screenshot(path=str(Path(tmp)/"mobile.png"),full_page=True)
    assert not errors,errors
    print("PASS: live dashboard default KPIs, dataset/status/type filters, incident details, CSV download, reset, mobile layout and no JS errors")
    browser.close()
