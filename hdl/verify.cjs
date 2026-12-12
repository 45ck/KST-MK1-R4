'use strict';

// The HDL sees the same events as the viewer, including paths to every state.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const Scene = require('../control/scene.js');

const modes = ['paused', 'playing', 'complete', 'fault'];
const commands = ['reset', 'play', 'pause', 'seek', 'sample'];
const reset = { type: 'reset' }, play = { type: 'play' }, pause = { type: 'pause' };
const seek = frame => ({ type: 'seek', frame });
const badSeek = seek(1201);
const stale = { ...Scene.sample(1), ageMs: 101 };

// Same 22 event classes as control/verify.cjs. Real-valued samples are
// represented on this interface only if they fall on its numeric grid.
function events(frame) {
    const sample = Scene.sample(frame + 1);
    const edits = [
        {}, { ageMs: 100 }, { angle: 120, demoKPa: 8 },
        { ageMs: 101 }, { ageMs: -1 }, { ageMs: NaN },
        { angle: null }, { angle: 120.01 }, { angle: -0.1 },
        { demoKPa: Infinity }, { demoKPa: 8.01 }, { demoKPa: -0.01 },
        { frame: 0 }, { frame: 1202 }
    ];
    return [
        play, pause, reset, seek(0), seek(600), seek(1200), badSeek, seek(1.5),
        ...edits.map(edit => ({ ...sample, ...edit }))
    ];
}

function fixed(x, scale, bits) {
    if (!Number.isFinite(x)) return null;
    const integer = Math.round(x * scale);
    const limit = 2 ** (bits - 1);
    if (Math.abs(x * scale - integer) > 1e-8 || integer < -limit || integer >= limit)
        return null;
    return integer;
}

function encode(e) {
    const cmd = commands.indexOf(e.type);
    assert.ok(cmd >= 0);
    const frame = Number.isInteger(e.frame) ? fixed(e.frame, 1, 12) : null;
    const age = fixed(e.ageMs, 1, 12);
    const angle = fixed(e.angle, 100, 15);
    const setting = fixed(e.demoKPa, 100, 11);
    const present = [age, angle, setting].every(x => x !== null);
    return [cmd, frame ?? 0, age ?? 0, angle ?? 0, setting ?? 0,
            Number(frame !== null), Number(present)];
}

function generate(file) {
    const fd = fs.openSync(file, 'w');
    let buffer = '', rows = 0, state = Scene.initial();
    function step(e) {
        state = Scene.next(state, e);
        const row = [...encode(e), modes.indexOf(state.mode), state.frame];
        buffer += row.join(' ') + '\n';
        if (buffer.length >= 32768) {
            fs.writeSync(fd, buffer);
            buffer = '';
        }
        return ++rows;
    }
    const expect = (mode, frame) => assert.deepEqual(state, { mode, frame });

    // Ordered traces give each intentional defect a specific failure site.
    step(reset);
    step(play);
    const staleRow = step(stale);
    expect('fault', 0);
    const retryRow = step(play);
    expect('fault', 0);
    step(reset);
    step(play);
    step({ ...Scene.sample(1), ageMs: 100 });
    expect('playing', 1);
    const skipRow = step(Scene.sample(3));
    expect('fault', 1);
    step(reset);
    step(play);
    for (let i = 1; i <= 1200; i++) step(Scene.sample(i));
    expect('complete', 1200);
    const completeRow = rows;
    step(seek(-1));
    expect('fault', 1200);
    step(reset);
    for (let i = 0; i <= 1200; i++) step(seek(i));
    expect('complete', 1200);

    // Visit the JS graph breadth first. For each edge, use a short path
    // through ordinary events to initialise the real clocked sequencer.
    const key = s => s.mode + '/' + s.frame;
    const initial = Scene.initial();
    const seen = new Map([[key(initial), initial]]);
    let edges = 0;
    for (const s of seen.values()) {
        const inputs = events(s.frame);
        assert.equal(inputs.length, 22);
        for (const e of inputs) {
            step(reset);
            if (s.frame !== 0) step(seek(s.frame));
            if (s.mode === 'playing') step(play);
            if (s.mode === 'fault') step(badSeek);
            expect(s.mode, s.frame);
            step(e);
            edges++;
            if (!seen.has(key(state))) seen.set(key(state), state);
        }
    }
    fs.writeSync(fd, buffer);
    fs.closeSync(fd);
    assert.equal(seen.size, 3602);
    assert.equal(edges, 79244);
    return { rows, states: seen.size, edges, staleRow, retryRow, skipRow, completeRow };
}

function invoke(bin, args) {
    const result = spawnSync(bin, args, { encoding: 'utf8' });
    if (result.error) throw result.error;
    if (result.signal) throw Error(bin + ' stopped by ' + result.signal);
    return { code: result.status, log: result.stdout + result.stderr };
}

function run() {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'kestrel-hdl-'));
    try {
        const vectors = path.join(dir, 'events.txt');
        const { rows, states, edges, staleRow, retryRow, skipRow, completeRow } = generate(vectors);
        const original = fs.readFileSync(path.join(__dirname, 'playback.sv'), 'utf8');
        const input = path.join(dir, 'dut.sv');
        const image = path.join(dir, 'test.vvp');
        const bench = path.join(__dirname, 'playback_tb.sv');
        function simulate(source) {
            fs.writeFileSync(input, source);
            const compile = invoke('iverilog',
                ['-g2012', '-Wall', '-s', 'playback_tb', '-o', image, input, bench]);
            assert.equal(compile.code, 0, compile.log);
            return invoke('vvp', [image, '+vectors=' + vectors, '+rows=' + rows]);
        }
        const mutations = [
            ['stale', 'age_ms <= 100', 'age_ms <= 101', staleRow, '3/0', '1/1'],
            ['retry', 'command == RESET', 'command == RESET || (mode == FAULT && command == PLAY)', retryRow, '3/0', '0/0'],
            ['skip', 'requested_frame == $signed', 'requested_frame >= $signed', skipRow, '3/1', '1/3'],
            ['end', 'if (requested_frame == LAST)', 'if (requested_frame > LAST)', completeRow, '2/1200', '1/1200']
        ];
        const failures = {};
        for (const [label, from, to, row, expected, observed] of mutations) {
            assert.equal(original.split(from).length, 2, 'Mutation site changed for ' + label);
            const broken = original.replace(from, to);
            const result = simulate(broken);
            const needle = 'row=' + row + ' expected=' + expected + ' actual=' + observed;
            assert.notEqual(result.code, 0, 'Missed defect ' + label);
            assert.ok(result.log.includes(needle), 'Unexpected failure for ' + label + '\n' + result.log);
            failures[label] = needle;
        }
        const good = simulate(original);
        assert.equal(good.code, 0, good.log);
        assert.ok(good.log.includes('PASS rows=' + rows), good.log);
        console.log(JSON.stringify({
            status: 'PASS', states, eventClasses: 22, edges, checkedClockEdges: rows,
            rejectedMutants: failures
        }, null, 2));
    } finally {
        fs.rmSync(dir, { recursive: true, force: true });
    }
}
run();
