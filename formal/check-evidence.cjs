'use strict';
// Model-check the KIP-0001 evidence-bundle release state machine and one
// deliberately weakened verifier. The tool jar is supplied outside the checkout.
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { createHash } = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const jar = process.env.TLA2TOOLS_JAR || process.argv[2];
if (!jar) {
  throw new Error('Set TLA2TOOLS_JAR or pass the path to tla2tools.jar.');
}
const jarPath = path.resolve(jar);
const expectedHash = '936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88';
assert.equal(
  createHash('sha256').update(fs.readFileSync(jarPath)).digest('hex'),
  expectedHash,
  'Use the tested TLA+ tools v1.7.4 jar.',
);

const modulePath = path.join(__dirname, 'KestrelEvidenceBundle.tla');
const configPath = path.join(__dirname, 'KestrelEvidenceBundle.cfg');
const model = fs.readFileSync(modulePath, 'utf8');
const config = fs.readFileSync(configPath, 'utf8');

function altered(text, before, after) {
  assert.equal(
    text.split(before).length,
    2,
    'Negative control no longer matches exactly once: ' + before,
  );
  return text.replace(before, after);
}

function run(spec, expectFailure = false) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'kestrel-evidence-tlc-'));
  try {
    fs.writeFileSync(path.join(dir, 'KestrelEvidenceBundle.tla'), spec);
    fs.writeFileSync(path.join(dir, 'KestrelEvidenceBundle.cfg'), config);
    const args = [
      '-Xmx512m',
      '-XX:+UseParallelGC',
      '-cp',
      jarPath,
      'tlc2.TLC',
      '-workers',
      '1',
      '-fp',
      '0',
      '-seed',
      '42',
      '-config',
      'KestrelEvidenceBundle.cfg',
      'KestrelEvidenceBundle.tla',
    ];
    const result = spawnSync('java', args, {
      cwd: dir,
      encoding: 'utf8',
      timeout: 120000,
    });
    if (result.error) throw result.error;
    const log = result.stdout + result.stderr;
    if (expectFailure) {
      assert.notEqual(result.status, 0, log);
      assert.match(
        log,
        /Invariant .* is violated|Invariant.*violated|Temporal properties were violated/,
        log,
      );
      const state = /State \d+:[\s\S]{0,800}/.exec(log)?.[0] || 'counterexample reported';
      return { status: result.status, counterexample: state.trim() };
    }
    assert.equal(result.status, 0, log);
    assert.match(log, /Model checking completed\. No error has been found/);
    const generated = Number(/(\d+) states generated/.exec(log)?.[1]);
    const distinct = Number(/(\d+) distinct states found/.exec(log)?.[1]);
    assert(Number.isSafeInteger(generated) && generated > 0, log);
    assert(Number.isSafeInteger(distinct) && distinct > 0, log);
    return { generated, distinct };
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

const checked = run(model);
const weakened = altered(
  model,
  'VerifyAccept == /\\ state = "Loaded"\n                /\\ Safe\n',
  'VerifyAccept == /\\ state = "Loaded"\n                /\\ TRUE\n',
);
const negative = run(weakened, true);

console.log(JSON.stringify({
  solver: 'TLC 2.19 from TLA+ tools v1.7.4',
  ...checked,
  invariants: 6,
  progressProperties: 2,
  negativeControl: {
    defect: 'accept an unsafe loaded bundle',
    ...negative,
  },
  scope: 'Release-workflow model only. Rust validates concrete files and records.',
}, null, 2));
