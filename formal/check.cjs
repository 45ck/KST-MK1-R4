'use strict';
// Compare the controller shipped inside the offline timeline with TLC's labelled graph.
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { createHash } = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');

const read = name => fs.readFileSync(path.join(__dirname, name), 'utf8');
const jar = process.env.TLA2TOOLS_JAR || process.argv[2];
if (!jar) throw new Error('Set TLA2TOOLS_JAR or pass the path to tla2tools.jar. See formal/README.md.');
const jarPath = path.resolve(jar);
const expectedHash = '936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88';
assert.equal(createHash('sha256').update(fs.readFileSync(jarPath)).digest('hex'), expectedHash,
             'Use the tested TLA+ tools v1.7.4 jar.');
const source = read('../control/scene.js');
const model = read('Playback.tla');
const config = read('Playback.cfg');
assert(read('../control/timeline.html').includes(source), 'Rebuild the offline page using node control/verify.cjs');
const scene = require('../control/scene.js');

function altered(text, before, after) {
  assert.equal(text.split(before).length, 2, 'Negative control no longer matches exactly once: ' + before);
  return text.replace(before, after);
}

function explore(spec, expectFailure = false) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'kestrel-tlc-'));
  try {
    fs.writeFileSync(path.join(dir, 'Playback.tla'), spec);
    fs.writeFileSync(path.join(dir, 'Playback.cfg'), config);
    const args = ['-Xmx256m', '-XX:+UseParallelGC', '-cp', jarPath, 'tlc2.TLC',
      '-workers', '1', '-fp', '0', '-seed', '42', '-userFile', 'edges.txt', 'Playback.tla'];
    const run = spawnSync('java', args, { cwd: dir, encoding: 'utf8', timeout: 120000 });
    if (run.error) throw run.error;
    const log = run.stdout + run.stderr;
    if (expectFailure) {
      assert.equal(run.status, 13, log);
      assert.match(log, /Temporal properties were violated/);
      assert.match(log, /player = <<"fault", \d+>>\s+State \d+: Stuttering/);
      return;
    }
    assert.equal(run.status, 0, log);
    assert.match(log, /Model checking completed\. No error has been found/);
    assert.match(log, /Checking 2 branches of temporal properties for the complete state space/);
    assert.match(log, /3602 distinct states found, 0 states left on queue/);
    return fs.readFileSync(path.join(dir, 'edges.txt'), 'utf8');
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

// Each label has a concrete witness. Expected next states come entirely from TLC.
const witness = {
  play: {type:'play'}, pause: {type:'pause'}, reset: {type:'reset'},
  start: {type:'seek', frame:0}, middle: {type:'seek', frame:600},
  end: {type:'seek', frame:1200}, badSeek: {type:'seek', frame:1201},
  fractional: {type:'seek', frame:1.5},
  good: {}, limit: {ageMs:100}, atAngleLimit: {angle:120, demoKPa:8},
  stale: {ageMs:101}, future: {ageMs:-1}, missingClock: {ageMs:NaN},
  missingAngle: {angle:null}, outOfRange: {angle:120.01}, negativeAngle: {angle:-0.1},
  missingSetting: {demoKPa:Infinity}, overSetting: {demoKPa:8.01},
  negativeSetting: {demoKPa:-0.01}, replay: {frame:0}, skip: {frame:1202}
};
const events = Object.keys(witness);
assert.equal(events.length, 22);

function relation(lines) {
  const graph = new Map();
  for (const line of lines.trim().split(/\r?\n/)) {
    const match = /^<<"edge", "(\w+)", (\d+), "(\w+)", "(\w+)", (\d+)>>$/.exec(line);
    assert(match, 'Unexpected TLC edge format: ' + line);
    const [, mode, frame, event, nextMode, nextFrame] = match;
    const start = mode + '/' + frame, end = nextMode + '/' + nextFrame;
    if (!graph.has(start)) graph.set(start, new Map());
    const row = graph.get(start);
    // Temporal checks can visit an edge a second time. Reject nondeterminism.
    if (row.has(event)) assert.equal(row.get(event), end, start + ' ' + event);
    row.set(event, end);
  }
  assert.equal(graph.size, 3602);
  for (const row of graph.values()) {
    assert.equal(row.size, events.length);
    for (const event of events) assert(graph.has(row.get(event)), 'Incomplete graph for ' + event);
  }
  return graph;
}

function key(s) {
  assert(Number.isInteger(s.frame));
  return s.mode + '/' + s.frame;
}

function compare(graph, controller) {
  const origin = controller.initial();
  assert.equal(key(origin), 'paused/0');
  const queue = [{state: origin}];
  const seen = new Set([key(origin)]);
  let edges = 0;
  for (let i = 0; i < queue.length; i++) {
    const state = Object.freeze(queue[i].state);
    const row = graph.get(key(state));
    for (const event of events) {
      const sample = witness[event];
      const input = sample.type ? sample : {...controller.sample(state.frame + 1), ...sample};
      const next = controller.next(state, Object.freeze(input));
      const expected = row.get(event);
      edges++;
      if (key(next) !== expected) {
        const sequence = [event];
        for (let at = i; at > 0; at = queue[at].parent) sequence.push(queue[at].via);
        return {sequence: sequence.reverse(), expected, observed: key(next)};
      }
      if (!seen.has(expected)) {
        queue.push({state: next, via: event, parent: i});
        seen.add(expected);
      }
    }
  }
  assert.equal(seen.size, graph.size);
  assert.equal(edges, 79244);
  return {states: seen.size, events: events.length, edges};
}

// The TLA+ abstraction contains three valid seeks. Sweep the entire slider
// separately against the documented seek contract, including fault and end.
function checkSeeks(graph) {
  let count = 0;
  for (const from of graph.keys()) {
    const [mode, frame] = from.split('/');
    const state = Object.freeze({mode, frame: Number(frame)});
    for (let target = 0; target <= 1200; target++) {
      const result = scene.next(state, {type:'seek', frame:target});
      const expectedMode = mode === 'fault' ? 'fault' : target === 1200 ? 'complete' : 'paused';
      const expectedFrame = mode === 'fault' ? state.frame : target;
      assert.equal(result.mode, expectedMode);
      assert.equal(result.frame, expectedFrame);
      count++;
    }
  }
  assert.equal(count, 3602 * 1201);
  return count;
}

function rejection(graph, before, after, shortest, expected, observed) {
  const module = {};
  vm.runInNewContext(altered(source, before, after), {module});
  const mismatch = compare(graph, module.exports);
  assert.deepEqual(mismatch, {sequence:shortest, expected, observed});
  return mismatch;
}

// A user who never presses Reset can stay in fault indefinitely.
explore(altered(model, ' /\\ WF_player(Recover)', ''), true);
const graph = relation(explore(model));
const stale = rejection(graph, 'e.ageMs>100', 'e.ageMs>1000',
  ['play','stale'], 'fault/0', 'playing/1');
const boundary = rejection(graph, 'e.ageMs>100', 'e.ageMs>=100',
  ['play','limit'], 'playing/1', 'fault/0');
const reset = rejection(graph, "if(e.type==='reset')return initial();",
  "if(e.type==='reset' && s.mode!=='fault')return initial();",
  ['badSeek','reset'], 'paused/0', 'fault/0');
const checked = compare(graph, scene);
assert.equal(checked.edges, 79244, JSON.stringify(checked));
console.log(JSON.stringify({
  solver: 'TLC 2.19', ...checked, seekCases: checkSeeks(graph),
  negativeControls: {stale, boundary, reset, noEventualReset: 'temporal counterexample'},
  scope: 'Offline replay only. Liveness depends on valid samples and user reset.'
}, null, 2));
