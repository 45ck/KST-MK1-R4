"""Compare three local FA-01 traces with the frozen ideal desk-pivot prediction."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = '6fdb9cf3a64c2351f7c7e1f87f7ae9d3e28970586579de1e4bfe429c490958f6'
SCOPE = 'FA-01 desk timing only. File hashes cannot authenticate an experiment.'
MAX_GAP = 1 / 60 + 0.00001  # Includes rounding at microsecond precision.


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), 'Duplicate manifest key')
    return obj


def number(row, key):
    x = row.get(key)
    require(type(x) in (float, int) and math.isfinite(x) and x > 0,
            f'Expected a positive finite {key}')
    return x


def parse_trace(raw):
    rows = csv.reader(io.StringIO(raw.decode('utf-8-sig')), strict=True)
    require(next(rows, None) == ['time_s', 'angle_deg'], 'Expected time_s,angle_deg')
    result = []
    for row in rows:
        require(len(result) < 12001, 'Trace must contain at most 12,001 samples')
        require(len(row) == 2, 'Expected two fields per frame')
        try:
            t, a = map(float, row)
        except ValueError:
            raise ValueError('Invalid frame value') from None
        require(math.isfinite(a) and abs(a) <= 180 and math.isfinite(t),
                'Invalid angle or time')
        require(0 < t - result[-1][0] <= MAX_GAP if result else t == 0,
                'Start at zero, use increasing timestamps and at least 60 samples/s')
        result.append((t, a))
    require(result and 6 <= result[-1][0] < 6 + MAX_GAP, 'Expected a six-second record')
    return result


def timing(series, reference, angle_error, time_error):
    # Bracket true sign changes. A touch followed by a return is not a crossing.
    require(abs(abs(series[0][1]) - reference['release_deg']) + angle_error <= 0.5,
            'Initial angle outside the 5 degree study window')
    period = reference['ideal_period_s']
    gap = max(v[0] - u[0] for u, v in zip(series, series[1:]))
    crossings = []
    last = None
    for t, a in series:
        if t > 6 or abs(a) <= angle_error:
            continue
        if last and a * last[1] < 0:
            t0, a0 = last
            crossing = t0 + (t - t0) * a0 / (a0 - a)
            crossings.append((crossing, t - t0))
        last = t, a
    result = dict(samples=len(series), crossing_count=len(crossings),
                  crossings_s=[t for t, _ in crossings], max_gap_s=gap, decision='inconclusive')
    if len(crossings) < 7:
        return dict(result, reason='Fewer than seven crossings')
    t0, b0 = crossings[0]
    t6, b6 = crossings[6]
    observed = (t6 - t0) / 3
    # Reserve at least one frame at each endpoint. Use wider brackets when
    # adjacent angles are indistinguishable from zero at the given precision.
    margin = (max(b0, gap) + max(b6, gap) + 2 * time_error) / 3
    error = abs(observed - period)
    result.update(mean_s=observed, margin_s=margin, signed_error_s=observed - period)
    if any(b > 4 * gap for _, b in crossings[:7]):
        result['reason'] = 'Ambiguous crossing bracket'
    elif any(abs((v[0] - u[0]) * 2 / period - 1) > 0.3
             for u, v in zip(crossings[:6], crossings[1:7])):
        result['reason'] = 'Uneven half cycles. Inspect missed or spurious changes'
    elif error + margin <= 0.05 * period:
        result['decision'] = 'inside_window'
    elif error - margin > 0.05 * period:
        result['decision'] = 'outside_window'
    else:
        result['reason'] = 'Timing allowance straddles the limit'
    return result


def local_file(folder, name):
    require(isinstance(name, str) and name and name == Path(name).name,
            'Supply a local filename in the manifest directory')
    f = folder / name
    require(not f.is_symlink() and f.is_file() and f.stat().st_size > 0,
            'Missing, empty or linked file')
    return f


def analyse(path):
    path = Path(path).resolve(strict=True)
    require(not path.is_relative_to(ROOT) or path.is_relative_to(ROOT / 'private'),
            'Keep observations outside source control')
    require(path.is_file() and path.stat().st_size < 100_000, 'Expected a small JSON manifest')
    raw = path.read_bytes()
    record = json.loads(raw, object_pairs_hook=unique_object)
    require(isinstance(record, dict) and record.get('kind') in ('physical', 'synthetic'),
            'Declare physical or synthetic input')
    physical = record['kind'] == 'physical'
    model = (ROOT / 'bench' / 'reference.json').read_bytes()
    require(digest(model) == record.get('reference_sha256') == REFERENCE,
            'Prediction does not match the frozen reference')
    ref = json.loads(model)
    mass_g = number(record, 'mass_g')
    balance_mm = number(record, 'balance_mm')
    dt = number(record, 'time_error_s')
    require(dt < MAX_GAP, 'Timestamp uncertainty exceeds the sampling interval')
    da = number(record, 'angle_error_deg')
    trials = record.get('trials')
    require(isinstance(trials, list) and len(trials) == 3, 'Expected three trials')
    sources, traces, scores = set(), set(), []
    for row in trials:
        require(isinstance(row, dict) and row.get('kind') == record['kind'],
                'Inconsistent trial provenance')
        trace = local_file(path.parent, row.get('trace'))
        require(trace.stat().st_size <= 1_000_000, 'Trace too large')
        data = trace.read_bytes()
        require(digest(data) == row.get('trace_sha256'), 'Trace hash mismatch')
        series = parse_trace(data)
        fingerprint = tuple(series)
        require(fingerprint not in traces, 'Repeated numerical trace')
        traces.add(fingerprint)
        score = timing(series, ref, da, dt)
        score['trace_sha256'] = digest(data)
        if physical:
            source = local_file(path.parent, row.get('source'))
            hasher = hashlib.sha256()
            with source.open('rb') as stream:
                for block in iter(lambda: stream.read(65536), b''):
                    hasher.update(block)
            key = hasher.hexdigest()
            require(key == row.get('source_sha256'), 'Source hash mismatch')
            require(key not in sources and key != digest(data), 'Repeated source or reused CSV')
            sources.add(key)
            score['source_sha256'] = key
        scores.append(score)

    require(sources.isdisjoint({s['trace_sha256'] for s in scores}), 'Source reused a CSV')
    mass = ref['mass_kg'] * 1000
    mass_ok = abs(mass_g - mass) <= max(1.0, 0.03 * mass)
    balance_ok = abs(balance_mm - 1000 * ref['distance_m']) <= 5.0
    decisions = {r['decision'] for r in scores}
    deviation = None
    if 'inconclusive' not in decisions:
        values = [s['mean_s'] for s in scores]
        median = statistics.median(values)
        deviation = max(abs(p - median) / median for p in values)
    if not mass_ok or not balance_ok:
        status = 'different_setup'
    elif deviation is None:
        status = 'inconclusive'
    elif deviation > 0.03:
        status = 'not_repeatable'
    elif 'outside_window' in decisions:
        status = 'outside_window'
    else:
        status = 'inside_window'
    return dict(scope=SCOPE, provenance='physical_self_report' if physical else 'synthetic',
                independently_verified=False, manifest_sha256=digest(raw), reference_sha256=REFERENCE,
                ideal_s=ref['ideal_period_s'], decision=status, mass_matches=mass_ok,
                balance_matches=balance_ok, max_deviation_from_median=deviation, trials=scores)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', nargs='?', type=Path)
    args = parser.parse_args(argv)
    if not args.manifest:
        print(json.dumps(dict(scope=SCOPE, decision='no_data', independently_verified=False)))
        return 2
    try:
        result = analyse(args.manifest)
    except (ValueError, csv.Error, OverflowError, RecursionError) as exc:
        result = dict(scope=SCOPE, decision='invalid_record', error=str(exc))
    except OSError:
        result = dict(scope=SCOPE, decision='invalid_record', error='Cannot read local inputs')
    print(json.dumps(result, allow_nan=False, indent=2))
    if result['decision'] == 'invalid_record':
        return 2
    return 0 if result['decision'] == 'inside_window' else 1


if __name__ == '__main__':
    raise SystemExit(main())
