# Kestrel integration schemas

These schemas define the only public interchange surface for private research producers.

| Schema | Record |
| --- | --- |
| `evidence-bundle.schema.json` | Provenance, privacy classification, units, validity limits and file hashes |
| `wearer-envelope.schema.json` | Synthetic bounding dimensions and explicit uncertainty |
| `motion-trace.schema.json` | Synthetic joint angles, rates and bounded samples |

The Rust validator in `src/integration.rs` applies a stricter operational profile. It rejects unknown fields, path traversal, symlink escape, duplicate identifiers, incorrect hashes, private or clinical classification, fewer than three wearer envelopes, missing required motions and non-monotonic sample time.

JSON Schema alone does not prove that the records are true. The manifest binds the exact bytes and states the narrow domain in which the records may be used.
