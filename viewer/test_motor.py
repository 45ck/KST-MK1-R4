"""Exercise the offline motor panel and compare every plotted point with the traces."""
import json
import os
from pathlib import Path
import shutil
import sys
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
traces = json.loads((HERE / 'motor-data.json').read_text())
errors = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),
                                 args=['--disable-dev-shm-usage', '--disable-gpu', '--no-zygote'])
    page = browser.new_page(viewport={'width': 1440, 'height': 920})
    page.context.set_offline(True)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('requestfailed', lambda r: errors.append(r.url))
    page.goto((HERE.parent / 'Kestrel-Lab.html').as_uri() + '?gpu=0')
    page.evaluate('document.fonts.ready')
    page.click('#wrist')
    page.click('#motorTab')
    assert page.is_visible('#motorPanel') and page.is_hidden('#motionPanel')
    for name in ('brake', 'steady', 'load'):
        page.click('#'+name)
        page.click('#motorPanel summary')
        assert name in page.inner_text('#traceCommand')
        page.click('#motorPanel summary')
        assert page.get_attribute('#'+name, 'aria-pressed') == 'true'
        # Decode the actual visible SVG, independently of the plotted in-page array.
        paths = page.locator('#plotRows .series').evaluate_all("els => els.map(e=>e.getAttribute('d'))")
        assert len(paths)==3
        for column,(s,low,high) in enumerate(zip(paths,[0,-2,0],[80,3,10])):
            points=s[1:].split('L')
            assert len(points)==2001
            for n,point in enumerate(points):
                x,y=map(float, point.split())
                assert x==n/2 and 1.99<=y<=98.01
                assert abs((98-y)*(high-low)/96+low-traces[name][n][column]) < 0.00005
        page.click('#changeTime')
        assert page.input_value('#traceTime')=='10'
        page.click('#endTime')
        for el,value in zip(page.locator('#plotRows output').all_inner_texts(),traces[name][-1]):
            assert abs(float(el.split()[0])-value)<=0.00501
    for width in (1440, 1024, 768, 390, 320):
        page.set_viewport_size({'width':width,'height':920})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.evaluate("new Set(['load','steady','brake'].map(x=>document.getElementById(x).offsetTop)).size===1")
        assert page.evaluate("""Array.from(document.querySelectorAll('#motorPanel button,header button'))
         .every(el=>el.scrollWidth<=el.clientWidth+1)""")
        if len(sys.argv)>1 and width in (390,1440):
            page.screenshot(path=str(Path(sys.argv[1])/f'motor-{width}.png'),full_page=True)
    page.click('#playTrace')
    page.wait_for_function("Number(document.querySelector('#traceTime').value) > 0.05")
    page.click('#playTrace')
    assert page.inner_text('#playTrace')=='Play'
    page.locator('#traceTime').press('Home')
    assert page.inner_text('#traceClock')=='0.00 s'
    page.locator('#traceTime').press('ArrowRight')
    assert page.inner_text('#traceClock')=='0.01 s'
    page.click('#playTrace')
    page.click('#motionTab')
    assert 'J114' in page.inner_text('#pos')
    page.click('#motorTab')
    assert page.inner_text('#playTrace')=='Play'
    before=page.input_value('#traceTime')
    page.wait_for_timeout(100)
    assert before==page.input_value('#traceTime')
    assert not errors,errors
    browser.close()
print('PASS. Three scenarios, 18,009 plotted values, five widths, pause, seek, return and resume.')
