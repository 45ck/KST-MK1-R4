use std::process::Command;

fn launch(args: &[&str]) -> std::process::Output {
    Command::new(env!("CARGO_BIN_EXE_kestrel"))
        .args(args)
        .output()
        .unwrap()
}

#[test]
fn help_is_available_without_running_a_study() {
    for cmd in ["motor", "turn", "pendulum"] {
        let result = launch(&[cmd, "--help"]);
        assert!(result.status.success());
        assert!(String::from_utf8(result.stdout).unwrap().contains(cmd));
    }
}

#[test]
fn malformed_requests_do_not_produce_a_trace() {
    for args in [
        &["unknown"][..],
        &["check", "discard"],
        &["turn", "1", "1", "1", "90", "-10"],
        &["motor", "--voltage", "inf", "--csv"],
        &["pendulum", "-1"],
    ] {
        let result = launch(args);
        assert!(!result.status.success());
        assert!(result.stdout.is_empty());
        assert!(!result.stderr.is_empty());
    }
}

#[test]
fn braking_ends_input_but_does_not_eliminate_stored_heat() {
    let result = launch(&["motor", "brake", "--csv"]);
    assert!(result.status.success());
    let text = String::from_utf8(result.stdout).unwrap();
    let rows: Vec<Vec<f64>> = text
        .lines()
        .skip(1)
        .map(|row| row.split(',').map(|v| v.parse::<f64>().unwrap()).collect())
        .collect();
    assert_eq!(rows.len(), 2001);
    assert_eq!(rows[1000][4], rows[2000][4]);
    assert!(rows[2000][3] > 0.0 && rows[2000][3] < rows[1000][3]);
}
