"""Draw the README plate directly from the offline reference renderer. Requires Playwright."""
import os
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
plate = """
async () => {
 const view = document.createElement("section")
 view.id = "plate"
 view.innerHTML = '<div class="idmark">' + document.querySelector('header svg').outerHTML + ' WAYREST ADVANCED RESEARCH</div>' +
  '<div class="mark">KESTREL</div><div class="gen">MARK I &nbsp; / &nbsp; GENESIS</div>' +
  '<div class="tech">KST-MK1-R4</div><div class="meta">74 groups &nbsp; / &nbsp; 56,432 triangles</div>' +
  '<div class="models"></div>'
 document.body.prepend(view)
 const css = document.createElement("style")
 css.textContent = [
  "#plate{position:relative; width:1440px;height:540px;overflow:hidden;color:#eef6f6;background:radial-gradient(ellipse 62% 125% at 74% 39%,#263e4c,#0a1722 85%)}",
  "#plate .idmark,#plate .mark,#plate .gen,#plate .tech,#plate .meta{position:absolute;left:54px}",
  "#plate .idmark{top:52px;display:flex;align-items:center;gap:16px;font:18px M;letter-spacing:1.2px;color:#b3cbd3}",
  "#plate svg{width:49px}#plate .mark{font:700 148px/1 C;left:49px;top:138px;letter-spacing:-2px}",
  "#plate .gen{top:299px;font:700 42px/1 C;letter-spacing:4px;color:#93ecd7}",
  "#plate .tech{top:413px;border-top:1px solid #46606c;padding-top:16px;width:389px;font:21px M;color:#f0f5fa}",
  "#plate .meta{top:465px;font:17px M;color:#adc4ce}",
  "#plate .models{position:absolute;right:28px;top:30px;display:flex}",
  "#plate figure{margin:0;text-align:center;width:280px;border-left:1px solid #49647166}",
  "#plate figcaption{color:#b8cfd8;font:18px M;padding-top:13px;letter-spacing:1px}",
  "#plate canvas{display:block;width:280px;height:438px}",
  "#plate figure:last-child figcaption{color:#93ecd7}"
 ].join('')
 document.head.append(css)
 const pack=M[4].pack
 for(const [layer,label] of [['wearer','01  WEARER'],['frame','02  FRAME'],['natural','03  SHELL']]){
  const item=document.createElement("figure")
  const cv=document.createElement("canvas");cv.width=840;cv.height=1314
  const caption=document.createElement("figcaption");caption.textContent=label
  item.append(cv,caption);view.querySelector(".models").append(item)
  const cam=Studio.camera(pack,{az:.34,el:.027,zoom:1,layer:'natural',spread:0,selected:-1},280,438,6,5)
  if(layer!=='natural')cam.active=cam.active.filter(i=>i<(layer==='wearer'?12:34))
  Studio.cpu(cv.getContext("2d"),raw[4])(cv,cam)
 }
 if(pack.total!==56432 || pack.parts.length!==74)throw Error('Refresh the labels for the current mesh')
 await document.fonts.ready
}
"""
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or shutil.which('chromium'), args=['--disable-dev-shm-usage','--disable-gpu','--no-zygote','--renderer-process-limit=1'])
    page = browser.new_page(viewport={"width":1440,"height":900})
    page.goto((root/'Kestrel-Lab.html').as_uri())
    page.evaluate(plate)
    page.locator('#plate').screenshot(path=str(root/'images'/'kestrel.png'))
    browser.close()
