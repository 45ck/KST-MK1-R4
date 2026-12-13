//! Fail-closed import of public, synthetic human-machine evidence bundles.
//!
//! The validator intentionally uses only the Rust standard library. A public
//! Kestrel checkout never needs access to a private Wayrest repository.

include!("integration/parser.rs");
include!("integration/sha256.rs");
include!("integration/manifest.rs");
include!("integration/files.rs");
include!("integration/records.rs");
include!("integration/public.rs");
#[cfg(test)]
include!("integration/tests.rs");
