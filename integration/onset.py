"""Resample the start of the R5 reach independently of the display frame rate."""
import argparse
import json
from math import degrees
from pathlib import Path

from scipy.integrate import solve_ivp

from check_rig import evaluate
from replay import ROOT, Test, configs, readmesh, state

DEST = Path(__file__).with_name('onset.json')


def inspect(source, reference):
    # Before the first command the capacitor supplies only the unchanging idle load.
    # Integrate to the first knot and then request every millisecond through 1.5 s.
    cap = 0.75 if source == 'limited' else 6.

    def rates(t, y):
        return evaluate(t, y, cap, True)[0]

    start = solve_ivp(rates, (0, 1), [18*cap]+[0.]*9, method='DOP853', rtol=1e-11, atol=1e-13)
    if not start.success:
        raise ValueError(start.message)
    run = solve_ivp(rates, (1, 1.5), start.y[:, -1], method='DOP853', max_step=.005,
                    t_eval=[i/1000 for i in range(1000, 1501)], rtol=1e-11, atol=1e-13)
    if not run.success or len(run.t) != 501:
        raise ValueError('Incomplete early reach')
    display = Test(readmesh(ROOT/'fit/r5.npz'))
    display.baseline = display.evaluate(next(configs()))[0]
    first = {}
    previous = {'wearer': set(), 'equipment': set()}
    for ms, row in enumerate(run.y.T, start=1000):
        right, left = degrees(row[2]), degrees(row[6])
        if ms % 100 == 0:
            frame = reference[ms//100]
            if max(abs(right-frame['right_deg']), abs(left-frame['left_deg'])) > 2e-7:
                raise ValueError('Divergence at a Rust sample')
        pairs = state(display, dict(time_s=ms/1000, right_deg=right, left_deg=left))
        added = pairs - display.baseline
        for name, delta in [('wearer', {p for p in pairs if p[0] <= 12}),
                            ('equipment', {p for p in added if p[0] > 12})]:
            if ms % 100 == 0:
                key = 'wearer_pairs' if name == 'wearer' else 'added_equipment'
                if sorted(100*i+j for i, j in delta) != frame[key]:
                    raise ValueError('Different surface pairs at shared sample')
            if delta and name not in first:
                if previous[name] or ms == 1000:
                    raise ValueError('Expected a clear sample immediately before contact')
                first[name] = dict(last_clear_ms=ms-1, first_hit_ms=ms,
                                   arm_deg=round(right, 6), pairs=[list(p) for p in sorted(delta)])
            previous[name] = delta
    if set(first) != {'wearer', 'equipment'}:
        raise ValueError('Missing expected contact')
    return first


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    saved = json.loads((ROOT/'integration/telemetry.json').read_text())
    # The source disconnects only at 4 s. Compare the identical stored segment too.
    if saved['outage'][:16] != saved['nominal'][:16]:
        raise ValueError('The unmodified early outage trace should equal nominal')
    answer = dict(scope='501 samples per distinct supply, 1.000 to 1.500 s inclusive. '
                        'Earlier contacts between samples remain possible. Outage matches nominal here.',
                  nominal=inspect('nominal', saved['nominal']),
                  limited=inspect('limited', saved['limited']))
    if args.write:
        DEST.write_text(json.dumps(answer, indent=2)+'\n')
    if json.loads(DEST.read_text()) != answer:
        raise ValueError('Early reach differs from recorded contact window')
    print(json.dumps(answer))


if __name__ == '__main__':
    main()
