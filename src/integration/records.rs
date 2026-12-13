fn validate_wearers(values: &[Json]) -> Result<usize, String> {
    let mut ids = BTreeSet::new();
    for (index, value) in values.iter().enumerate() {
        let where_ = format!("wearers[{index}]");
        let object = value.object(&where_)?;
        exact_keys(
            object,
            &[
                "schema_version",
                "wearer_id",
                "synthetic",
                "stature_mm",
                "shoulder_breadth_mm",
                "chest_depth_mm",
                "mass_kg",
                "source",
                "uncertainty",
            ],
            &where_,
        )?;
        if required(object, "schema_version", &where_)?.string(&format!("{where_}.schema_version"))? != "1.0.0" {
            return Err(format!("{where_}.schema_version must equal 1.0.0"));
        }
        let id = nonempty(required(object, "wearer_id", &where_)?, &format!("{where_}.wearer_id"))?;
        if !ids.insert(id.clone()) {
            return Err(format!("duplicate wearer_id {id:?}"));
        }
        if !required(object, "synthetic", &where_)?.bool(&format!("{where_}.synthetic"))? {
            return Err(format!("{where_}.synthetic must be true"));
        }
        in_range(required(object, "stature_mm", &where_)?, &format!("{where_}.stature_mm"), 1200.0, 2300.0)?;
        in_range(
            required(object, "shoulder_breadth_mm", &where_)?,
            &format!("{where_}.shoulder_breadth_mm"),
            250.0,
            700.0,
        )?;
        in_range(
            required(object, "chest_depth_mm", &where_)?,
            &format!("{where_}.chest_depth_mm"),
            120.0,
            500.0,
        )?;
        in_range(required(object, "mass_kg", &where_)?, &format!("{where_}.mass_kg"), 30.0, 250.0)?;
        nonempty(required(object, "source", &where_)?, &format!("{where_}.source"))?;
        let uncertainty = required(object, "uncertainty", &where_)?
            .object(&format!("{where_}.uncertainty"))?;
        exact_keys(uncertainty, &["length_mm", "mass_kg"], &format!("{where_}.uncertainty"))?;
        in_range(
            required(uncertainty, "length_mm", &format!("{where_}.uncertainty"))?,
            &format!("{where_}.uncertainty.length_mm"),
            0.0,
            100.0,
        )?;
        in_range(
            required(uncertainty, "mass_kg", &format!("{where_}.uncertainty"))?,
            &format!("{where_}.uncertainty.mass_kg"),
            0.0,
            20.0,
        )?;
    }
    if ids.len() < 3 {
        return Err(format!("at least 3 synthetic wearer envelopes are required, got {}", ids.len()));
    }
    Ok(ids.len())
}

fn validate_motions(values: &[Json]) -> Result<(usize, usize), String> {
    let mut ids = BTreeSet::new();
    let mut total_samples = 0;
    for (index, value) in values.iter().enumerate() {
        let where_ = format!("motions[{index}]");
        let object = value.object(&where_)?;
        exact_keys(
            object,
            &[
                "schema_version",
                "motion_id",
                "joint",
                "synthetic",
                "source",
                "samples",
            ],
            &where_,
        )?;
        if required(object, "schema_version", &where_)?.string(&format!("{where_}.schema_version"))? != "1.0.0" {
            return Err(format!("{where_}.schema_version must equal 1.0.0"));
        }
        let id = nonempty(required(object, "motion_id", &where_)?, &format!("{where_}.motion_id"))?;
        if !ids.insert(id.clone()) {
            return Err(format!("duplicate motion_id {id:?}"));
        }
        nonempty(required(object, "joint", &where_)?, &format!("{where_}.joint"))?;
        if !required(object, "synthetic", &where_)?.bool(&format!("{where_}.synthetic"))? {
            return Err(format!("{where_}.synthetic must be true"));
        }
        nonempty(required(object, "source", &where_)?, &format!("{where_}.source"))?;
        let samples = required(object, "samples", &where_)?.array(&format!("{where_}.samples"))?;
        if samples.len() < 2 {
            return Err(format!("{where_}.samples needs at least 2 samples"));
        }
        let mut previous = None;
        for (sample_index, sample) in samples.iter().enumerate() {
            let sample_where = format!("{where_}.samples[{sample_index}]");
            let sample = sample.object(&sample_where)?;
            exact_keys(
                sample,
                &[
                    "time_s",
                    "angle_deg",
                    "angular_velocity_deg_s",
                    "lower_deg",
                    "upper_deg",
                ],
                &sample_where,
            )?;
            let time = in_range(required(sample, "time_s", &sample_where)?, &format!("{sample_where}.time_s"), 0.0, 600.0)?;
            if previous.is_some_and(|last| time <= last) {
                return Err(format!("{sample_where}.time_s must increase strictly"));
            }
            previous = Some(time);
            let angle = in_range(
                required(sample, "angle_deg", &sample_where)?,
                &format!("{sample_where}.angle_deg"),
                -180.0,
                180.0,
            )?;
            in_range(
                required(sample, "angular_velocity_deg_s", &sample_where)?,
                &format!("{sample_where}.angular_velocity_deg_s"),
                -1000.0,
                1000.0,
            )?;
            let low = in_range(
                required(sample, "lower_deg", &sample_where)?,
                &format!("{sample_where}.lower_deg"),
                -180.0,
                180.0,
            )?;
            let high = in_range(
                required(sample, "upper_deg", &sample_where)?,
                &format!("{sample_where}.upper_deg"),
                -180.0,
                180.0,
            )?;
            if low > angle || angle > high {
                return Err(format!("{sample_where} must satisfy lower_deg <= angle_deg <= upper_deg"));
            }
        }
        total_samples += samples.len();
    }
    let missing: Vec<_> = REQUIRED_MOTIONS
        .iter()
        .copied()
        .filter(|id| !ids.contains(*id))
        .collect();
    if !missing.is_empty() {
        return Err(format!("required motions are missing: {}", missing.join(", ")));
    }
    Ok((ids.len(), total_samples))
}

