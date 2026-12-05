use std::{env, ffi::OsStr, io, path::PathBuf, process::Command};

// Keep cargo-clippy's own option parsing (including --fix and forwarded lints).
// Interpose only between its frontend and Cargo's workspace-wrapper fingerprint.
fn run() -> io::Result<i32> {
    let mut args = env::args_os().skip(1);
    let first = args
        .next()
        .ok_or_else(|| io::Error::other("missing Clippy invocation"))?;
    let mut command = if first == OsStr::new("empire-worktree-clippy") {
        // Cargo plugin: CARGO is the real binary in the selected toolchain.
        let cargo =
            PathBuf::from(env::var_os("CARGO").ok_or_else(|| io::Error::other("missing CARGO"))?);
        let mut frontend =
            Command::new(cargo.with_file_name(format!("cargo-clippy{}", env::consts::EXE_SUFFIX)));
        frontend
            .env("EMPIRE_CLIPPY_CARGO", cargo)
            .env("CARGO", env::current_exe()?)
            .arg("clippy");
        frontend
    } else if let Some(cargo) = env::var_os("EMPIRE_CLIPPY_CARGO") {
        // The real frontend selected its driver, encoded its lint arguments,
        // and asked us to run cargo check/fix. Only namespace workspace units.
        let driver = env::var_os("RUSTC_WORKSPACE_WRAPPER")
            .ok_or_else(|| io::Error::other("Clippy did not select a driver"))?;
        let mut check = Command::new(&cargo);
        check
            .env_remove("EMPIRE_CLIPPY_CARGO")
            .env("CARGO", cargo)
            .env("EMPIRE_CLIPPY_DRIVER", driver)
            .env("RUSTC_WORKSPACE_WRAPPER", env::current_exe()?)
            .arg(first);
        check
    } else {
        // Cargo workspace wrapper: execute the original driver with the real
        // rustc as its first argument. Registry crates do not pass through here.
        let driver = env::var_os("EMPIRE_CLIPPY_DRIVER")
            .ok_or_else(|| io::Error::other("missing Clippy driver"))?;
        let mut lint = Command::new(driver);
        lint.arg(first);
        lint
    };
    Ok(command.args(args).status()?.code().unwrap_or(1))
}

fn main() {
    match run() {
        Ok(code) => std::process::exit(code),
        Err(error) => {
            eprintln!("Could not run worktree Clippy: {error}");
            std::process::exit(1);
        }
    }
}
