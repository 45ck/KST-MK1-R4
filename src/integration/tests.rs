#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn temporary(name: &str) -> PathBuf {
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let path = std::env::temp_dir().join(format!("kestrel-{name}-{}-{stamp}", std::process::id()));
        fs::create_dir_all(&path).unwrap();
        path
    }

    fn wearers() -> String {
        [
            ("syn-small", 1650, 390, 220, 62),
            ("syn-reference", 1800, 440, 250, 82),
            ("syn-large", 2050, 520, 310, 118),
        ]
        .into_iter()
        .map(|(id, stature, shoulder, chest, mass)| {
            format!(r#"{{"schema_version":"1.0.0","wearer_id":"{id}","synthetic":true,"stature_mm":{stature},"shoulder_breadth_mm":{shoulder},"chest_depth_mm":{chest},"mass_kg":{mass},"source":"test synthetic envelope","uncertainty":{{"length_mm":10,"mass_kg":2}}}}"#)
        })
        .collect::<Vec<_>>()
        .join("\n")
            + "\n"
    }

    fn motions() -> String {
        REQUIRED_MOTIONS
            .iter()
            .enumerate()
            .map(|(index, id)| {
                let end = 20 + index as i32 * 10;
                format!(r#"{{"schema_version":"1.0.0","motion_id":"{id}","joint":"right_shoulder","synthetic":true,"source":"test synthetic trace","samples":[{{"time_s":0,"angle_deg":0,"angular_velocity_deg_s":0,"lower_deg":-1,"upper_deg":1}},{{"time_s":1,"angle_deg":{end},"angular_velocity_deg_s":{end},"lower_deg":{},"upper_deg":{}}}]}}"#, end - 2, end + 2)
            })
            .collect::<Vec<_>>()
            .join("\n")
            + "\n"
    }

    fn write_bundle(root: &Path) {
        let wearers = wearers();
        let motions = motions();
        fs::write(root.join("wearers.jsonl"), &wearers).unwrap();
        fs::write(root.join("motions.jsonl"), &motions).unwrap();
        let manifest = format!(
            r#"{{
  "schema_version": "1.0.0",
  "bundle_id": "test-bundle",
  "producer": {{"repository": "45ck/test", "commit": "0123456789abcdef0123456789abcdef01234567", "generated_at": "2026-12-14T00:00:00Z"}},
  "classification": {{"synthetic": true, "personal_data": false, "clinical_claim": false, "physical_safety_claim": false}},
  "coordinate_system": "right-handed X forward Y left Z up",
  "units": {{"length": "mm", "angle": "deg", "time": "s", "mass": "kg"}},
  "validity_domain": ["software integration"],
  "limitations": ["not physical evidence"],
  "files": [
    {{"path": "wearers.jsonl", "sha256": "{}", "bytes": {}, "media_type": "application/x-ndjson", "schema": "schemas/wearer-envelope.schema.json"}},
    {{"path": "motions.jsonl", "sha256": "{}", "bytes": {}, "media_type": "application/x-ndjson", "schema": "schemas/motion-trace.schema.json"}}
  ]
}}"#,
            sha256_hex(wearers.as_bytes()),
            wearers.len(),
            sha256_hex(motions.as_bytes()),
            motions.len()
        );
        fs::write(root.join(MANIFEST), manifest).unwrap();
    }

    #[test]
    fn parser_and_digest_known_answers() {
        check().unwrap();
        assert_eq!(
            sha256_hex(b""),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
        assert_eq!(parse_json(r#"["\uD83D\uDE80",-1.25e2,true,null]"#).unwrap().array("x").unwrap().len(), 4);
        assert!(parse_json(r#"{"x":1,"x":2}"#).unwrap_err().contains("duplicate"));
        assert!(parse_json("01").is_err());
    }

    #[test]
    fn valid_bundle_passes() {
        let root = temporary("valid");
        write_bundle(&root);
        let report = verify_bundle(&root).unwrap();
        assert_eq!(report.wearer_count, 3);
        assert_eq!(report.motion_count, 5);
        assert_eq!(report.sample_count, 10);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn private_or_claiming_bundle_fails_closed() {
        for field in ["personal_data", "clinical_claim", "physical_safety_claim"] {
            let root = temporary(field);
            write_bundle(&root);
            let path = root.join(MANIFEST);
            let text = fs::read_to_string(&path).unwrap();
            fs::write(&path, text.replace(&format!("\"{field}\": false"), &format!("\"{field}\": true"))).unwrap();
            assert!(verify_bundle(&root).unwrap_err().contains(field));
            fs::remove_dir_all(root).unwrap();
        }
    }

    #[test]
    fn changed_file_and_path_escape_fail() {
        let root = temporary("tamper");
        write_bundle(&root);
        fs::write(root.join("wearers.jsonl"), "{}\n").unwrap();
        assert!(verify_bundle(&root).unwrap_err().contains("bytes"));
        write_bundle(&root);
        let path = root.join(MANIFEST);
        let text = fs::read_to_string(&path).unwrap();
        fs::write(&path, text.replace("\"wearers.jsonl\"", "\"../wearers.jsonl\"")) .unwrap();
        assert!(verify_bundle(&root).unwrap_err().contains("non-normal"));
        fs::remove_dir_all(root).unwrap();
    }

    #[cfg(unix)]
    #[test]
    fn symlink_escape_fails_closed() {
        use std::os::unix::fs::symlink;

        let root = temporary("symlink");
        write_bundle(&root);
        let outside = temporary("outside");
        let escaped = wearers();
        fs::write(outside.join("wearers.jsonl"), &escaped).unwrap();
        fs::remove_file(root.join("wearers.jsonl")).unwrap();
        symlink(outside.join("wearers.jsonl"), root.join("wearers.jsonl")).unwrap();
        assert!(verify_bundle(&root).unwrap_err().contains("outside the bundle"));
        fs::remove_dir_all(root).unwrap();
        fs::remove_dir_all(outside).unwrap();
    }

    #[test]
    fn domain_mutants_fail_for_expected_reason() {
        let root = temporary("domain");
        write_bundle(&root);
        let path = root.join("motions.jsonl");
        let original = fs::read_to_string(&path).unwrap();
        let changed = original.replace("\"time_s\":1", "\"time_s\":0");
        fs::write(&path, &changed).unwrap();
        let manifest_path = root.join(MANIFEST);
        let manifest = fs::read_to_string(&manifest_path).unwrap();
        let old_hash = sha256_hex(original.as_bytes());
        let new_hash = sha256_hex(changed.as_bytes());
        fs::write(
            &manifest_path,
            manifest
                .replace(&old_hash, &new_hash)
                .replace(&format!("\"bytes\": {}", original.len()), &format!("\"bytes\": {}", changed.len())),
        )
        .unwrap();
        assert!(verify_bundle(&root).unwrap_err().contains("increase strictly"));
        fs::remove_dir_all(root).unwrap();
    }
}
