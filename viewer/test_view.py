"""Offline browser test. Optional second CLI argument is an image output directory."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os, sys, csv, shutil
here=Path(__file__).resolve().parent
src=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else here.parent/'Kestrel-Lab.html'
imgs=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None
def save(name):
 if imgs:page.screenshot(path=str(imgs/(name+'.png')),full_page=True)
def capture(name):
 if imgs:
  import base64
  for i in ('a','b'):
   url=page.locator('#'+i).evaluate("c=>c.toDataURL()")
   (imgs/(name+'-'+i+'.png')).write_bytes(base64.b64decode(url.split(',')[1]))
def test_width(w):
 assert page.evaluate('document.documentElement.scrollWidth')<=w
 assert page.evaluate("Array.from(document.querySelectorAll('button')).every(x=>x.scrollWidth<=x.clientWidth+1)")
def expect(a,b):
 assert page.inner_text('#s1')==str(a) and page.inner_text('#s2')==str(b)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or shutil.which('chromium'),args=['--no-sandbox','--disable-gpu','--disable-dev-shm-usage','--no-zygote','--renderer-process-limit=1'])
 errors=[];widths=[1440,1024,768,390,320]
 page=b.new_page(viewport={'width':1440,'height':935});page.on('pageerror',lambda err:errors.append(str(err)))
 page.context.set_offline(True)
 page.on('request',lambda req:errors.append(req.url) if req.url.startswith(('http:', 'https:')) else None)
 page.goto(src.as_uri());page.evaluate("document.fonts.ready")
 if errors:raise ValueError(errors)
 assert 'Genesis' in page.title()
 assert page.locator('#poses option').count()==114
 expect(59,36)
 assert page.locator('#r4').get_attribute('aria-pressed')=='true'
 save('desktop');capture('full')
 page.click('#color');capture('pairs')
 page.click('#frame');capture('frame')
 page.click('#pilot');capture('pilot')
 page.click('#reset');page.select_option('#poses','81');capture('reach');save('motion')
 page.click('#rest');page.click('#r1')
 for w in widths:
  page.set_viewport_size({'width':w,'height':935 if w>=768 else 844});page.wait_for_timeout(90)
  expect(59,25);test_width(w)
  if w==390:save('phone')
  page.select_option('#focus','115');test_width(w);assert 'Pelvic' in page.inner_text('#detail')
  if w==1440:save('pair')
  page.click('#reset')
  page.click('#r2');expect(59,55);test_width(w);page.click('#r4');expect(59,36);test_width(w)
  page.click('#issue');expect(70,64);assert 'clear → contact' in page.inner_text('#detail')
  page.click('#r4');assert 'clear → clear' in page.inner_text('#detail')
  page.click('#wrist');expect(70,65);test_width(w)
  assert '134 → 132' in page.inner_text('#data')
  assert 'Crown' in page.inner_text('#detail') and 'clear → contact' in page.inner_text('#detail')
  if w in (390,1440):save('cuff-'+str(w))
  page.select_option('#focus','2272');assert 'Jaw' in page.inner_text('#detail') and 'clear → contact' in page.inner_text('#detail')
  assert page.locator('#next').is_disabled()
  page.click('#rest');page.click('#reset');page.click('#r1')
  page.click('#next');expect(61,25)
  page.select_option('#poses','36');test_width(w);assert 'New wearer' in page.inner_text('#data')
  page.click('#rotL');page.click('#rotR');page.click('#back');page.click('#rest');page.click('#reset')
  assert page.evaluate("displays.every(d=>d.groups.reduce((s,g)=>s+g.v.length/9,0)===56432)")
  assert page.evaluate("displays.every(d=>d.canvas.getContext('2d').getImageData(0,0,d.canvas.width,d.canvas.height).data.filter((x,i)=>i%4===3&&x).length>1000)")
 for ix,name in enumerate(['original','large','linked','stable','review']):
  rows=list(csv.DictReader((here.parent/'poses'/name/'states.csv').open()))
  assert page.evaluate('(j)=>M[j].states.slice(0,112).map(x=>[x[0].length,x[1]])',ix)==[[int(r['wearer_pairs']),int(r['equipment_pairs'])] for r in rows]
 assert not errors,errors
 print('Passed',widths,'offline, C067, J114 and 560 pairs of contact totals by model and position.')
 b.close()
