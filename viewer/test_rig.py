"""Exercise the R5 offline rig, including navigation, traces and displayed geometry."""
import hashlib
import json
import numpy as np
import os
from pathlib import Path
import shutil
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
LAB = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "Kestrel-Lab.html"
IMAGES = Path(sys.argv[2]) if len(sys.argv) > 2 else None


def main():
    if not __debug__:
        raise RuntimeError('Keep Python assertions enabled')
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM") or shutil.which('chromium'),
            args=['--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage',
                  '--no-zygote', '--renderer-process-limit=1'])
        page = browser.new_page(viewport={"width": 1320, "height": 900})
        page.context.set_offline(True)
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on('requestfailed', lambda req: errors.append(req.url))
        page.goto(LAB.as_uri() + '?gpu=0')
        page.evaluate('document.fonts.ready')
        page.click('#wrist')
        assert not page.is_visible('#rigCanvas')
        # Observe the original 3D buffers passed to the renderer. Starting from
        # the unposed vertices, test the independent closed form after seeking.
        page.evaluate("""() => {
            const create=Studio.create;
            Studio.create=(cv, groups)=>{
                if(cv.id==='rigCanvas')window.drawn=groups;
                return create(cv,groups);
            };
            const data=JSON.parse(document.querySelector('#rigInput').textContent);
            window.trace=data.traces;
            window.rest=Studio.load(data.mesh);
            window.validFaces=groups=>groups.every(({v})=>{
                for(let i=0;i<v.length;i+=9){
                    const x=v[i+3]-v[i],y=v[i+4]-v[i+1],z=v[i+5]-v[i+2];
                    const a=v[i+6]-v[i],b=v[i+7]-v[i+1],c=v[i+8]-v[i+2];
                    if(!((y*c-z*b)**2+(z*a-x*c)**2+(x*b-y*a)**2>0))return false;
                }
                return true;
            });
        }""")
        # A coordinate rounded onto a neighbouring edge can flatten a small face.
        # Compare the actual binary32 vertices from the browser with the mesh.
        with np.load(ROOT/'fit/r5.npz',allow_pickle=False) as mesh:
            groups=mesh['part'].reshape(-1)
            xyz=mesh['xyz'][np.argsort(groups,kind='stable')].astype('<f4')
            assert list(np.bincount(groups)) == page.evaluate("rest.map(g=>g.v.length/9)")
            expected=hashlib.sha256(xyz.tobytes()).hexdigest()
            digest=page.evaluate("""async () => {
                const v=new Float32Array(rest.reduce((total,g)=>total+g.v.length,0));
                let n=0;
                for(const g of rest){v.set(g.v,n);n+=g.v.length}
                const hash=await crypto.subtle.digest('SHA-256',v.buffer);
                return [...new Uint8Array(hash)].map(v=>v.toString(16).padStart(2,'0')).join('');
            }""")
            assert digest==expected and page.evaluate("validFaces(rest)")
            assert not page.evaluate("validFaces([{v:new Float32Array(9)}])")
        assert page.evaluate("trace") == json.loads((ROOT/'integration/telemetry.json').read_text())
        page.click('#rigTab')
        assert page.is_visible('#rigCanvas') and page.is_hidden('#motionPanel')
        assert page.locator('#rigPrev').is_disabled()
        page.click('#rigNext')
        assert page.inner_text('#rigClock') == '0.1 s'
        page.click('#rigPrev')
        assert page.inner_text('#rigClock') == '0.0 s'
        page.locator('#rigTime').press('End')
        assert page.locator('#rigNext').is_disabled() and page.inner_text('#rigPlay') == 'Replay'
        page.click('#rigPlay')
        page.wait_for_function("Number(document.getElementById('rigTime').value) >= .2")
        page.click('#rigPlay')
        assert page.inner_text('#rigPlay') == 'Play'

        for key in ['outage','limited','nominal']:
            page.click('#rig'+key.capitalize())
            assert page.get_attribute('#rigCanvas','data-scenario') == key
            page.click('#rigProblem')
            expected_onset = '1.224 s' if key == 'limited' else '1.223 s'
            assert page.locator('#rigFine').count() == 1 and expected_onset in page.inner_text('#rigFine')
            assert page.inner_text('#rigClock') == '1.3 s'
            assert page.input_value('#rigFocus') == '149'
            assert 'Right shoulder dome' in page.inner_text('#rigEvent')
            page.click('#rigFull')
            assert page.evaluate("""key => {
                const r=trace[key];
                const goals=r.flatMap(row=>[row.right_deg,row.left_deg,row.target_right_deg,row.target_left_deg]);
                const all=Object.values(trace).flatMap(rows=>rows.flatMap(row=>[row.right_deg,row.left_deg,row.target_right_deg,row.target_left_deg]));
                const min=10*Math.floor(Math.min(...all)/10),max=10*Math.ceil(Math.max(...all)/10);
                const paths=['RightPath','LeftPath','RightPlan','LeftPlan'].map(id=>
                  document.getElementById('rig'+id).getAttribute('d').slice(1).split('L'));
                return goals.length===484 && paths.every((path,k)=>path.length===121 && path.every((s,i)=>{
                    const [x,y]=s.split(' ').map(Number);
                    return x===3*i && Math.abs(min+(92-y)*(max-min)/88-goals[4*i+k])<.0001;
                }));
            }""",key)
            page.click('#rigWorst')
            assert page.evaluate("""key => {
                const errors=trace[key].map(r=>Math.max(Math.abs(r.right_deg-r.target_right_deg),
                    Math.abs(r.left_deg-r.target_left_deg)));
                return Number(document.getElementById('rigCanvas').dataset.sample)===errors.indexOf(Math.max(...errors));
            }""",key)
            for pos in [30,40,55,70,83,120,0]:
                page.locator('#rigTime').evaluate("(e,p)=>{e.value=p/10;e.dispatchEvent(new Event('input'))}",pos)
                assert page.get_attribute('#rigCanvas','data-sample') == str(pos)
                assert page.evaluate("""([key,pos]) => {
                    if(!validFaces(drawn))return false;
                    const row=trace[key][pos];
                    const v=id=>document.getElementById('rig'+id).textContent;
                    if(['Supply','Available','Right','Left'].some(k=>!Number.isFinite(parseFloat(v(k)))))return false;
                    if(Number(v('WearerCount'))!==row.wearer_count ||
                       Number(v('EquipmentCount').split(' ')[0])!==row.added_equipment.length ||
                       Math.abs(parseFloat(v('Supply'))-row.bus_V)>.00501 ||
                       Math.abs(parseFloat(v('Available'))-row.remaining_J)>.00501)return false;
                    if(pos && Math.abs(parseFloat(v('Watts'))-10*(row.drawn_J-trace[key][pos-1].drawn_J))>.00501)return false;
                    if((v('Mode')==='Supply off')!==(row.mode==='outage'))return false;
                    for(const [i,angle] of [[4,row.right_deg],[21,row.right_deg],[8,row.left_deg],[29,row.left_deg],[72,0]]){
                        const a=angle*Math.PI/180,g=drawn[i].v,base=rest[i].v;
                        for(let j=0;j<base.length;j+=99){
                          const y=base[j+1],z=base[j+2]-1588;
                          if(g[j]!==base[j]||Math.abs(g[j+1]-y*Math.cos(a)-z*Math.sin(a))>.0003||
                            Math.abs(g[j+2]-1588+y*Math.sin(a)-z*Math.cos(a))>.0003)return false;
                        }
                    }
                    return true;
                }""",[key,pos]),(key,pos)
        page.click('#rigColour')
        if page.locator('#rigProblem').is_enabled():
            page.click('#rigProblem')
            page.select_option('#rigFocus',index=1)
            assert page.inner_text('#rigLayer')=='Isolated pair'
            assert '×' in page.inner_text('#rigEvent')
        page.click('#rigFrame')
        page.click('#rigBody')
        page.locator('#rigCanvas').press('ArrowLeft')
        page.click('#rigReset')
        assert page.inner_text('#rigLayer') == 'Full display'
        page.locator('#rigTime').evaluate("(e)=>{e.value=3.5;e.dispatchEvent(new Event('input'))}")
        for width in [1440,1024,768,390,320]:
            page.set_viewport_size({'width':width, 'height':900})
            page.wait_for_timeout(80)
            assert page.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
                [...document.querySelectorAll('header button,#rigPanel button')].every(b=>b.scrollWidth<=b.clientWidth+1)"""),width
            if IMAGES and width in (1440,390):
                page.screenshot(path=str(IMAGES/f'rig-{width}.png'),full_page=True)
        page.click('#rigPlay')
        page.click('#motorTab')
        assert page.is_hidden('#rigPanel') and page.is_visible('#motorPanel')
        page.click('#motionTab')
        assert 'J114' in page.inner_text('#pos')
        page.click('#rigTab')
        assert page.inner_text('#rigPlay') == 'Play'
        before = page.input_value('#rigTime')
        page.wait_for_timeout(180)
        assert before==page.input_value('#rigTime')
        page.goto(LAB.as_uri()+'?gpu=0#rig')
        page.reload()
        assert page.is_visible('#rigCanvas') and page.is_hidden('#motionPanel')
        assert not errors,errors
        browser.close()
    print('PASS.',len(xyz),'triangles, matching R5 browser coordinates and no collapsed faces. Three rig scenarios, 1,452 chart values, 21 pose checks, five widths, navigation and playback.')


if __name__=='__main__':
    main()
