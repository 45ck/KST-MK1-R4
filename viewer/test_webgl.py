"""Check both rendering paths on the public file. Requires Chromium with SwiftShader."""
import os
from pathlib import Path
import shutil
import sys

from playwright.sync_api import sync_playwright

LAB = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / 'Kestrel-Lab.html'

# Count real uploads so a fallback or a stale buffer cannot silently pass.
PROBE = """
window.uploads = 0;
window.webglContexts = new Set();
const base = WebGLRenderingContext.prototype.bufferData;
WebGLRenderingContext.prototype.bufferData = function(...args) {
    uploads++;
    webglContexts.add(this);
    return base.apply(this, args);
};
"""
# The reference uses the same camera and transformed geometry as the actual draw.
# Pixel differences can arise from antialiasing, precision and edge fill rules.
COMPARE = """
rig => (rig ? [window.rigDisplay] : displays).map(d => {
    const actual = d.canvas, expected = document.createElement('canvas');
    const w = expected.width = actual.width, h = expected.height = actual.height;
    Studio.cpu(expected.getContext('2d'),d.groups)(expected, d.latest);
    const pixels = c => c.getContext('2d').getImageData(0, 0, w, h).data;
    const a = pixels(actual), b = pixels(expected);
    let common = 0, either = 0, error = 0, exact = true;
    for (let i=0; i<a.length; i+=4) {
        const x = a[i+3]>=128, y = b[i+3]>=128;
        if (x || y) either++;
        if (x && y) {
            common++;
            for(let j=i;j<i+3;j++)error+=Math.abs(a[j]-b[j]);
        }
        for(let j=i;j<i+4;j++)if(a[j]!==b[j])exact=false;
    }
    return {renderer:actual.dataset.renderer, pixels:common,
            overlap:common/Math.max(1,either), meanError:error/Math.max(1,3*common), exact};
})
"""


def check_frame(page, label, renderers, expected_uploads, *, rig=False):
    results = page.evaluate(COMPARE, rig)
    assert len(results) == len(renderers) == (1 if rig else 2)
    for pane, (score, mode) in enumerate(zip(results, renderers)):
        assert score['renderer'] == mode, (label, pane, score)
        assert score['pixels'] > 1000, (label, pane, score)
        assert score['overlap'] > .98 and score['meanError'] < 5, (label, pane, score)
        if mode == 'cpu':
            assert score['exact'], (label, pane, score)
    assert page.evaluate('uploads') == expected_uploads, (label, 'wrong geometry upload count')
    print(label, 'min overlap %.4f' % min(r['overlap'] for r in results),
          'max mean RGB error %.3f' % max(r['meanError'] for r in results))


def check_rig(page):
    # The R5 canvas is lazy. Capture its actual draw camera and group arrays
    # without altering geometry, update keys or the WebGL implementation.
    page.evaluate("""() => {
        const create = Studio.create;
        Studio.create = (cv, groups) => {
            const view = create(cv, groups);
            if(cv.id==='rigCanvas'){
                window.rigDisplay = view;
                const draw = view.draw;
                view.draw = (canvas, camera) => {
                    view.latest = camera;
                    draw(canvas, camera);
                };
            }
            return view;
        };
    }""")
    page.click('#rigTab')
    assert page.evaluate('webglContexts.size') == 3
    check_frame(page, 'R5 rest', ['webgl'], 16, rig=True)
    before = page.evaluate("Array.from(rigDisplay.groups[21].v.slice(0,3))")

    def seek(t):
        page.locator('#rigTime').evaluate("""(el,time) => {
            el.value=time;
            el.dispatchEvent(new Event('input'));
        }""", t)
        assert page.get_attribute('#rigCanvas', 'data-sample') == str(round(t * 10))

    seek(3.5)
    assert page.evaluate("Array.from(rigDisplay.groups[21].v.slice(0,3))") != before
    check_frame(page, 'R5 reach', ['webgl'], 17, rig=True)
    page.click('#rigColour')
    check_frame(page, 'R5 contacts', ['webgl'], 18, rig=True)
    page.click('#rigOutage')
    seek(5.5)
    assert page.inner_text('#rigMode') == 'Supply off'
    check_frame(page, 'R5 outage', ['webgl'], 20, rig=True)
    page.evaluate("""() => {
        const gl = [...webglContexts][2];
        gl.getExtension('WEBGL_lose_context').loseContext();
    }""")
    page.wait_for_function("() => rigDisplay.canvas.dataset.renderer === 'cpu'", timeout=5000)
    check_frame(page, 'R5 context loss', ['cpu'], 20, rig=True)
    seek(8.3)
    check_frame(page, 'R5 recovery after loss', ['cpu'], 20, rig=True)


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions to check the display.')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),
            args=['--no-sandbox', '--disable-dev-shm-usage', '--enable-unsafe-swiftshader',
                  '--use-gl=angle', '--use-angle=swiftshader'])
        page = browser.new_page(viewport={'width': 1200, 'height': 840})
        page.context.set_offline(True)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.add_init_script(PROBE)

        def load(query):
            page.goto(LAB.as_uri() + query)
            page.evaluate("""() => {
                for(const d of displays){
                    const render = d.draw;
                    d.draw = (cv, cam) => {d.latest=cam; render(cv,cam)};
                }
                paint();
            }""")

        load('?gpu=1')
        gl = ['webgl', 'webgl']
        check_frame(page, 'R4 rest', gl, 2)
        assert page.evaluate('webglContexts.size') == 2
        page.click('#color')
        check_frame(page, 'R4 highlight', gl, 4)
        page.select_option('#poses', '81')
        check_frame(page, 'R4 reach', gl, 6)
        page.click('#r1')
        check_frame(page, 'R1 reach', gl, 7)
        page.click('#issue')
        check_frame(page, 'R3 C067', gl, 9)
        page.click('#r4')
        check_frame(page, 'R4 C067', gl, 10)
        page.click('#wrist')
        check_frame(page, 'R4 J114 crown', gl, 12)
        page.select_option('#focus', '2272')
        check_frame(page, 'R4 J114 jaw', gl, 14)
        before = page.evaluate('displays[1].latest.ox')
        page.click('#rotR')
        page.wait_for_function('x => displays[1].latest.ox !== x', arg=before)
        check_frame(page, 'camera orbit', gl, 14)

        page.evaluate("""() => {
            const gl = [...webglContexts][1];
            gl.getExtension('WEBGL_lose_context').loseContext();
        }""")
        page.wait_for_function("() => displays[1].canvas.dataset.renderer === 'cpu'", timeout=5000)
        check_frame(page, 'context loss', ['webgl', 'cpu'], 14)
        page.click('#rest')
        check_frame(page, 'rest after loss', ['webgl', 'cpu'], 15)
        check_rig(page)
        load('?gpu=0')
        check_frame(page, 'forced CPU', ['cpu', 'cpu'], 0)
        page.add_init_script("""
            const original = HTMLCanvasElement.prototype.getContext;
            HTMLCanvasElement.prototype.getContext = function(type, ...opts) {
                return type === 'webgl' ? null : original.call(this, type, ...opts);
            };
        """)
        load('')
        check_frame(page, 'no WebGL', ['cpu', 'cpu'], 0)
        assert not errors, errors
        browser.close()


if __name__ == '__main__':
    main()
