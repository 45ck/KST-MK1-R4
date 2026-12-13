# Evidence-bundle state model

`KestrelEvidenceBundle.tla` models every Boolean combination of synthetic classification, private-data status, claim status, hashes, schemas and required record families.

The model permits a suit-state change only after a safe bundle reaches `Verified` and then `Released`. An unsafe bundle reaches `Rejected` and leaves the model unchanged.

Run it with the repository's pinned TLA+ toolchain:

```sh
java -cp "$TLA2TOOLS_JAR" tlc2.TLC -config formal/KestrelEvidenceBundle.cfg formal/KestrelEvidenceBundle.tla
```

The model checks workflow logic. Rust checks concrete JSON, paths, byte counts, SHA-256, records and domain bounds. Neither check proves that synthetic values represent real human behaviour.
