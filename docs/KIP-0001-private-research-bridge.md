# KIP-0001 decision: keep private research behind a public evidence contract

**Status:** proposed for the 0.4 software line  
**Decision date:** 14 December 2026

## Context

Kestrel needs richer wearer, motion, study and assurance inputs. Some relevant Wayrest work is private. A direct package, submodule, CI checkout or runtime API would make the public project non-reproducible and could leak data or unsupported claims.

## Decision

Kestrel accepts only reviewed, public evidence bundles. Each bundle is immutable by digest, self-describes its producer commit and limits, and contains no declared personal data. The public Rust executable validates the bytes and required domain cases with no third-party package.

## Consequences

- Private repositories can improve their models without becoming public dependencies.
- Public contributors can reproduce every accepted import.
- Export is deliberate rather than automatic.
- The first contract carries only coarse synthetic geometry and kinematics.
- Force, pressure, tissue, fatigue, thermal and injury models need separate schemas and evidence before Kestrel can consume them.
- A valid bundle can still contain scientifically poor synthetic values. Scientific review and WEAR authority remain separate from format validation.

## Rejected alternatives

| Alternative | Reason rejected |
| --- | --- |
| Private Git submodules | Public clones cannot reproduce the build. |
| Runtime call to a private service | Mutable, credentialed and unavailable offline. |
| Copy arbitrary CSV files | No strict schema, provenance, privacy or claim boundary. |
| Publish private research repositories | Unnecessary disclosure and weak separation of authority. |
| Trust a producer-generated success flag | The consumer must recompute checks from exact bytes. |
