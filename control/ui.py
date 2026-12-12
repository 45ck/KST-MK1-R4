"""Optional browser checks. Set CHROME_BIN to a Chromium binary."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ.get('CHROME_BIN'),headless=True,args=['--disable-dev-shm-usage','--disable-gpu','--renderer-process-limit=1'])
    err=[]
    for w in [320,390,768,1250]:
        page=b.new_page()
        page.set_default_timeout(7000)
        page.on('pageerror',lambda exc:err.append(str(exc)))
        page.on('requestfailed',lambda req:err.append(req.url))
        page.set_viewport_size({'width':w,'height':844})
        page.goto(Path(__file__).resolve().with_name('timeline.html').as_uri())
        assert page.evaluate('document.documentElement.scrollWidth')==w
        assert page.inner_text('#state').lower()=='paused'
        page.click('#play');page.wait_for_function('Number(document.getElementById("seek").value)>3')
        page.click('#play');assert page.inner_text('#state').lower()=='paused'
        page.click('#change');assert page.inner_text('#setting')=='6 kPa'
        page.click('#stale');assert page.inner_text('#state').lower()=='fault'
        assert page.input_value('#seek')=='600' and page.is_disabled('#play')
        page.click('#reset');assert page.input_value('#seek')=='0'
        page.click('#end');assert page.inner_text('#actual')=='14.55 mJ'
        assert page.inner_text('#possible')=='28.25 mJ' and page.is_disabled('#stale')
        page.goto((Path(__file__).resolve().parent/'source'/'linkage.html').as_uri())
        assert page.evaluate('document.documentElement.scrollWidth')==w, ('diagram overflow',w)
        page.locator('#bend').press('Home')
        assert page.inner_text('#torque')=='0 mN·m'
        page.click('#reset')
        assert page.input_value('#bend')=='90' and page.inner_text('#torque')=='13.31 mN·m'
        page.click('#play')
        page.wait_for_function('Number(document.getElementById("bend").value)<89')
        page.click('#play')
        assert page.inner_text('#play')=='Resume'
        page.get_by_role('link',name='Power calculator').click()
        assert page.evaluate('document.documentElement.scrollWidth')==w, ('energy overflow',w)
        assert page.inner_text('#run')=='69.1 min'
        page.locator('#eff').press('Home')
        assert 'short' in page.inner_text('#result')
        page.click('#reset')
        assert '152 Wh' in page.inner_text('#result')
        page.get_by_role('link',name='Linkage diagram').click()
        assert page.input_value('#pressure')=='4'
        page.close()
        print(w,'pass')
    b.close(); assert not err,err
