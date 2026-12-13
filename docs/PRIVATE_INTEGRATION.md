# Public/private research bridge

**Decision:** Kestrel may consume outputs from private Wayrest research, but the public repository never reads a private repository, secret, account, person-level record or mutable remote file.

The interchange unit is a small **public evidence bundle**. A producer exports only synthetic or independently releasable records. Kestrel validates the bundle locally, fails closed and preserves the producer commit, file hashes, units, coordinate system, validity domain and limitations.

## Architecture

```mermaid
flowchart LR
  subgraph PRIVATE[Private research boundary]
    H[Human systems model] --> E[Producer-specific exporter]
    A[Actor and motion library] --> E
    R[Empirical study workspace] --> E
    W[Engineering assurance register] --> G[Release authority]
    E --> G
  end

  G -->|reviewed public bundle| B[(bundle.json + JSONL)]

  subgraph PUBLIC[Public Kestrel repository]
    B --> V[Dependency-free Rust validator]
    V -->|accepted| S[Suit simulation input]
    V -->|rejected| Q[No import]
    S --> O[Bounded result + limitations]
  end
```

The private producer can change independently. Kestrel depends only on the versioned public contract in `schemas/`.

## Required flow

```mermaid
flowchart TD
  P[Freeze producer commit and export plan] --> X[Generate synthetic candidate]
  X --> C{Contains personal data, secrets or restricted assets?}
  C -- yes --> R[Reject and retain privately]
  C -- no --> H[Calculate byte counts and SHA-256]
  H --> A[Independent authority reviews classification and claims]
  A --> D{Approved for public release?}
  D -- no --> R
  D -- yes --> I[Copy bundle into public working branch]
  I --> V[cargo run --release --locked --offline -- integration-check PATH]
  V --> T{Validator and project tests pass?}
  T -- no --> R
  T -- yes --> M[Merge with exact evidence and residual risks]
```

## Repository responsibilities

| Workspace | Responsibility | Public output |
| --- | --- | --- |
| Human systems model | Synthetic wearer envelopes, joint definitions and uncertainty | Wearer and motion JSONL only |
| Actor Foundry | Reproducible rig-to-joint mapping and environmental fixtures | Mapping metadata or releasable fixtures |
| Empirical Research | Frozen protocol, outcomes and disconfirming controls | Redacted protocol and aggregate evidence when approved |
| WEAR | Hazard profile, requirements, evidence review and release decision | Signed or reproducible public receipt when available |
| Kestrel | Validate inputs, replay suit models, state limits and publish commands | Public code, fixtures, reports and regression tests |

No producer has authority to claim physical safety. A Kestrel software pass has authority only over the exact software checks named in its report.

## Contract enforced by Rust

The `integration-check` command rejects a bundle when any of these conditions occurs:

1. The manifest has an unknown or missing field.
2. The bundle is not explicitly synthetic.
3. `personal_data`, `clinical_claim` or `physical_safety_claim` is true.
4. A producer commit is not a 40-character hexadecimal identifier.
5. Units differ from millimetres, degrees, seconds and kilograms.
6. A file path is absolute, contains `..`, or resolves outside the bundle through a symbolic link.
7. A byte count or SHA-256 digest differs.
8. A JSONL file has blank lines, malformed JSON, duplicate keys or unknown fields.
9. Fewer than three synthetic wearer envelopes exist.
10. Any required movement is absent: shoulder abduction, shoulder flexion, forward reach, recovery or power loss.
11. A trace has repeated or decreasing time, an out-of-range value, or uncertainty that does not contain its angle.

Run the committed demonstration:

```sh
cargo run --release --locked --offline -- integration-check fixtures/synthetic/kestrel-integration-v1
```

Expected result:

```text
Evidence bundle kestrel-public-synthetic-v1 accepted
2 hashed files, 3 synthetic wearers, 5 motions, 25 samples
Software-integration evidence only. No fit, comfort, clinical or physical-safety claim.
```

## Claim boundary

An accepted bundle proves only that:

- the manifest and records match the Kestrel public contract;
- the listed bytes match their SHA-256 digests;
- the records are classified as synthetic and non-clinical;
- the minimum public integration cases are present.

It does **not** prove that the producer model is correct, that the values represent a real person, or that the suit is safe, comfortable, strong, sealed or protective.

## Private-data rule

Do not export names, dates of birth, genomes, scans, medical observations, account identifiers, exact personal measurements, access tokens, private repository URLs embedded with credentials, or raw study responses. Aggregate data is not automatically safe: review re-identification risk before release.

## Change control

A breaking field, unit or interpretation change requires a new schema version. Keep the old validator and fixture until migration tests show that old bundles fail for the intended reason and new bundles pass. Record the shortest counterexample as a regression test.
