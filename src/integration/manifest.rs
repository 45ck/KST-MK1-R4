#[derive(Clone, Debug)]
struct FileEntry {
    path: String,
    sha256: String,
    bytes: u64,
    media_type: String,
    schema: String,
}

#[derive(Clone, Debug)]
struct Manifest {
    bundle_id: String,
    files: Vec<FileEntry>,
}

fn utc_timestamp(value: &str) -> bool {
    let bytes = value.as_bytes();
    bytes.len() == 20
        && bytes[4] == b'-'
        && bytes[7] == b'-'
        && bytes[10] == b'T'
        && bytes[13] == b':'
        && bytes[16] == b':'
        && bytes[19] == b'Z'
        && bytes
            .iter()
            .enumerate()
            .all(|(n, b)| matches!(n, 4 | 7 | 10 | 13 | 16 | 19) || b.is_ascii_digit())
}

fn commit_id(value: &str) -> bool {
    value.len() == 40 && value.bytes().all(|b| b.is_ascii_hexdigit())
}

fn sha_id(value: &str) -> bool {
    value.len() == 64 && value.bytes().all(|b| b.is_ascii_hexdigit())
}

fn parse_manifest(text: &str) -> Result<Manifest, String> {
    let root = parse_json(text)?;
    let object = root.object("manifest")?;
    exact_keys(
        object,
        &[
            "schema_version",
            "bundle_id",
            "producer",
            "classification",
            "coordinate_system",
            "units",
            "validity_domain",
            "limitations",
            "files",
        ],
        "manifest",
    )?;
    if required(object, "schema_version", "manifest")?.string("manifest.schema_version")? != "1.0.0" {
        return Err("manifest.schema_version must equal 1.0.0".into());
    }
    let bundle_id = nonempty(required(object, "bundle_id", "manifest")?, "manifest.bundle_id")?;

    let producer = required(object, "producer", "manifest")?.object("manifest.producer")?;
    exact_keys(producer, &["repository", "commit", "generated_at"], "manifest.producer")?;
    nonempty(required(producer, "repository", "manifest.producer")?, "manifest.producer.repository")?;
    let commit = required(producer, "commit", "manifest.producer")?
        .string("manifest.producer.commit")?;
    if !commit_id(commit) {
        return Err("manifest.producer.commit must be 40 hexadecimal characters".into());
    }
    let generated = required(producer, "generated_at", "manifest.producer")?
        .string("manifest.producer.generated_at")?;
    if !utc_timestamp(generated) {
        return Err("manifest.producer.generated_at must be YYYY-MM-DDTHH:MM:SSZ".into());
    }

    let class = required(object, "classification", "manifest")?
        .object("manifest.classification")?;
    exact_keys(
        class,
        &[
            "synthetic",
            "personal_data",
            "clinical_claim",
            "physical_safety_claim",
        ],
        "manifest.classification",
    )?;
    if !required(class, "synthetic", "manifest.classification")?
        .bool("manifest.classification.synthetic")?
    {
        return Err("bundle must be explicitly synthetic".into());
    }
    for key in ["personal_data", "clinical_claim", "physical_safety_claim"] {
        if required(class, key, "manifest.classification")?
            .bool(&format!("manifest.classification.{key}"))?
        {
            return Err(format!("manifest.classification.{key} must be false"));
        }
    }

    nonempty(
        required(object, "coordinate_system", "manifest")?,
        "manifest.coordinate_system",
    )?;
    let units = required(object, "units", "manifest")?.object("manifest.units")?;
    exact_keys(units, &["length", "angle", "time", "mass"], "manifest.units")?;
    for (key, expected) in [("length", "mm"), ("angle", "deg"), ("time", "s"), ("mass", "kg")] {
        if required(units, key, "manifest.units")?.string(&format!("manifest.units.{key}"))? != expected {
            return Err(format!("manifest.units.{key} must equal {expected:?}"));
        }
    }
    for key in ["validity_domain", "limitations"] {
        let values = required(object, key, "manifest")?.array(&format!("manifest.{key}"))?;
        if values.is_empty() {
            return Err(format!("manifest.{key} must not be empty"));
        }
        for (index, value) in values.iter().enumerate() {
            nonempty(value, &format!("manifest.{key}[{index}]"))?;
        }
    }

    let values = required(object, "files", "manifest")?.array("manifest.files")?;
    if values.is_empty() {
        return Err("manifest.files must not be empty".into());
    }
    let mut files = Vec::with_capacity(values.len());
    let mut paths = BTreeSet::new();
    for (index, value) in values.iter().enumerate() {
        let where_ = format!("manifest.files[{index}]");
        let entry = value.object(&where_)?;
        exact_keys(entry, &["path", "sha256", "bytes", "media_type", "schema"], &where_)?;
        let path = nonempty(required(entry, "path", &where_)?, &format!("{where_}.path"))?;
        if !paths.insert(path.clone()) {
            return Err(format!("duplicate manifest path {path:?}"));
        }
        let sha256 = required(entry, "sha256", &where_)?
            .string(&format!("{where_}.sha256"))?
            .to_ascii_lowercase();
        if !sha_id(&sha256) {
            return Err(format!("{where_}.sha256 must be 64 hexadecimal characters"));
        }
        let bytes = required(entry, "bytes", &where_)?.number(&format!("{where_}.bytes"))?;
        if bytes < 0.0 || bytes.fract() != 0.0 || bytes > u64::MAX as f64 {
            return Err(format!("{where_}.bytes must be a nonnegative integer"));
        }
        files.push(FileEntry {
            path,
            sha256,
            bytes: bytes as u64,
            media_type: nonempty(
                required(entry, "media_type", &where_)?,
                &format!("{where_}.media_type"),
            )?,
            schema: nonempty(required(entry, "schema", &where_)?, &format!("{where_}.schema"))?,
        });
    }
    Ok(Manifest { bundle_id, files })
}

