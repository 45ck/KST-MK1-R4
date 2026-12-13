/// Counts from a verified public bundle. No field is a physical-safety result.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct BundleReport {
    pub bundle_id: String,
    pub file_count: usize,
    pub wearer_count: usize,
    pub motion_count: usize,
    pub sample_count: usize,
}

/// Validate provenance, privacy classification, hashes, schemas and domain rules.
pub fn verify_bundle(root: &Path) -> Result<BundleReport, String> {
    let canonical_root = fs::canonicalize(root)
        .map_err(|error| format!("cannot resolve bundle directory {}: {error}", root.display()))?;
    if !canonical_root.is_dir() {
        return Err(format!("{} is not a directory", root.display()));
    }
    let manifest_path = root.join(MANIFEST);
    let manifest_text = fs::read_to_string(&manifest_path)
        .map_err(|error| format!("cannot read {}: {error}", manifest_path.display()))?;
    let manifest = parse_manifest(&manifest_text)?;
    let mut wearer_values = None;
    let mut motion_values = None;
    for entry in &manifest.files {
        if entry.media_type != "application/x-ndjson" {
            return Err(format!("{} media_type must be application/x-ndjson", entry.path));
        }
        let bytes = read_verified(root, &canonical_root, entry)?;
        if entry.schema.ends_with("wearer-envelope.schema.json") {
            if wearer_values.is_some() {
                return Err("bundle contains more than one wearer-envelope file".into());
            }
            wearer_values = Some(json_lines(&bytes, &entry.path)?);
        } else if entry.schema.ends_with("motion-trace.schema.json") {
            if motion_values.is_some() {
                return Err("bundle contains more than one motion-trace file".into());
            }
            motion_values = Some(json_lines(&bytes, &entry.path)?);
        } else {
            return Err(format!("{} uses an unsupported schema {}", entry.path, entry.schema));
        }
    }
    let wearer_count = validate_wearers(&wearer_values.ok_or("bundle has no wearer-envelope file")?)?;
    let (motion_count, sample_count) =
        validate_motions(&motion_values.ok_or("bundle has no motion-trace file")?)?;
    Ok(BundleReport {
        bundle_id: manifest.bundle_id,
        file_count: manifest.files.len(),
        wearer_count,
        motion_count,
        sample_count,
    })
}

/// Run the public bundle validator from the Kestrel command line.
pub fn run(args: &[String]) -> Result<String, String> {
    if matches!(args, [value] if value == "--help") {
        return Ok(USAGE.into());
    }
    let [directory] = args else {
        return Err(format!("Usage: {USAGE}"));
    };
    let report = verify_bundle(Path::new(directory))?;
    Ok(format!(
        "Evidence bundle {} accepted\n{} hashed files, {} synthetic wearers, {} motions, {} samples\nSoftware-integration evidence only. No fit, comfort, clinical or physical-safety claim.",
        report.bundle_id,
        report.file_count,
        report.wearer_count,
        report.motion_count,
        report.sample_count
    ))
}

/// Verify the dependency-free parser and digest implementation used by imports.
pub fn check() -> Result<String, String> {
    let digest = sha256_hex(b"abc");
    if digest != "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" {
        return Err("SHA-256 known-answer test failed".into());
    }
    let parsed = parse_json(r#"{"safe":true,"n":3,"text":"Kestrel"}"#)?;
    let object = parsed.object("self-check")?;
    if object.get("safe") != Some(&Json::Bool(true)) || object.len() != 3 {
        return Err("JSON parser self-check failed".into());
    }
    Ok("integration: strict JSON parser and SHA-256 known-answer test passed".into())
}

