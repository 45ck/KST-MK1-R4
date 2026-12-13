fn safe_relative(value: &str) -> Result<PathBuf, String> {
    let path = Path::new(value);
    if path.as_os_str().is_empty() || path.is_absolute() {
        return Err(format!("bundle path {value:?} must be relative"));
    }
    for component in path.components() {
        if !matches!(component, Component::Normal(_)) {
            return Err(format!("bundle path {value:?} contains a non-normal component"));
        }
    }
    Ok(path.to_owned())
}

fn read_verified(root: &Path, canonical_root: &Path, entry: &FileEntry) -> Result<Vec<u8>, String> {
    let relative = safe_relative(&entry.path)?;
    let path = root.join(relative);
    let canonical = fs::canonicalize(&path)
        .map_err(|error| format!("cannot resolve {}: {error}", path.display()))?;
    if !canonical.starts_with(canonical_root) {
        return Err(format!("{} resolves outside the bundle", path.display()));
    }
    let bytes = fs::read(&canonical)
        .map_err(|error| format!("cannot read {}: {error}", path.display()))?;
    if bytes.len() as u64 != entry.bytes {
        return Err(format!(
            "{} has {} bytes; manifest declares {}",
            entry.path,
            bytes.len(),
            entry.bytes
        ));
    }
    let actual = sha256_hex(&bytes);
    if actual != entry.sha256 {
        return Err(format!(
            "{} SHA-256 differs: expected {}, got {actual}",
            entry.path, entry.sha256
        ));
    }
    Ok(bytes)
}

fn json_lines(bytes: &[u8], where_: &str) -> Result<Vec<Json>, String> {
    let text = std::str::from_utf8(bytes).map_err(|_| format!("{where_} is not UTF-8"))?;
    let mut values = Vec::new();
    for (line_no, line) in text.lines().enumerate() {
        if line.trim().is_empty() {
            return Err(format!("{where_}: blank line {} is not permitted", line_no + 1));
        }
        values.push(
            parse_json(line).map_err(|error| format!("{where_}: line {}: {error}", line_no + 1))?,
        );
    }
    if values.is_empty() {
        return Err(format!("{where_} must contain at least one JSON value"));
    }
    Ok(values)
}

