use kestrel::{integration, motor, pendulum, rig, turn};
use std::io::{self, Write};
use std::process::ExitCode;
const HELP: &str = "Kestrel • desktop experiments and digital display geometry
Usage: kestrel <command>
  check                               verify all Rust studies
  integration-check <bundle-dir>      verify a public synthetic evidence bundle
  motor [steady|brake|load] [--voltage V] [--csv]
  pendulum [dry_mNm [damping_ratio [release_deg]]]
  turn [r4|r5] [width_mm height_mm shift_mm [start_deg end_deg]]
  rig [nominal|limited|outage] [--csv]
Run simulations only. No hardware interface.";
fn execute(args: &[String]) -> Result<String, String> {
    let Some((cmd, params)) = args.split_first() else {
        return Ok(HELP.to_owned());
    };
    match cmd.as_str() {
        "-h" | "--help" | "help" if params.is_empty() => Ok(HELP.to_owned()),
        "check" if params.is_empty() => Ok([
            pendulum::check()?,
            motor::check()?,
            turn::check()?,
            rig::check()?,
            integration::check()?,
        ]
        .join("\n")),
        "integration-check" => integration::run(params),
        "motor" => motor::run(params),
        "pendulum" => pendulum::run(params),
        "turn" => turn::run(params),
        "rig" => rig::run(params),
        _ => Err(format!("Invalid command or arguments.\n{HELP}")),
    }
}
fn main() -> ExitCode {
    let args: Vec<_> = std::env::args().skip(1).collect();
    match execute(&args) {
        Ok(s) => match writeln!(io::stdout().lock(), "{}", s.trim_end()) {
            Ok(()) => ExitCode::SUCCESS,
            Err(e) if e.kind() == io::ErrorKind::BrokenPipe => ExitCode::SUCCESS,
            Err(e) => {
                eprintln!("Output failed: {e}");
                ExitCode::FAILURE
            }
        },
        Err(e) => {
            eprintln!("{e}");
            ExitCode::FAILURE
        }
    }
}
