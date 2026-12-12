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
() => displays.map(d => {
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


def check_frame(page, label, renderers, expected_uploads):
    results = page.evaluate(COMPARE)
    assert len(results) == len(renderers) == 2
    for pane, (score, mode) in enumerate(zip(results, renderers)):
        assert score['renderer'] == mode, (label, pane, score)
        assert score['pixels'] > 1000, (label, pane, score)
        assert score['overlap'] > .98 and score['meanError'] < 5, (label, pane, score)
        if mode == 'cpu':
            assert score['exact'], (label, pane, score)
    assert page.evaluate('uploads') == expected_uploads, (label, 'wrong geometry upload count')
    print(label, 'min overlap %.4f' % min(r['overlap'] for r in results),
          'max mean RGB error %.3f' % max(r['meanError'] for r in results))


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
