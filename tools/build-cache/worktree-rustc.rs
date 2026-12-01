use std::{
    env,
    path::Path,
    process::{Command, ExitCode},
};

fn main() -> ExitCode {
    let mut args = env::args_os().skip(1);
    let Some(mut compiler) = args.next() else {
        return ExitCode::FAILURE;
    };
    if env::var_os("EMPIRE_WORKTREE_RUSTC_IDENTITY")
        .is_some_and(|identity| Path::new(&identity) == Path::new(&compiler))
    {
        // Cargo includes this path in workspace artifact hashes. The outer
        // wrapper can forward straight to the real compiler or Clippy.
        let Some(inner) = args.next() else {
            return ExitCode::FAILURE;
        };
        compiler = inner;
    }
    let mut command = if let Some(wrapper) = env::var_os("EMPIRE_WORKTREE_RUSTC_CACHE") {
        let mut command = Command::new(wrapper);
        command.arg(compiler);
        command
    } else {
        Command::new(compiler)
    };
    match command.args(args).status() {
        Ok(status) => ExitCode::from(
            status
                .code()
                .and_then(|code| u8::try_from(code).ok())
                .unwrap_or(1),
        ),
        Err(error) => {
            eprintln!("Unable to start the workspace compiler: {error}");
            ExitCode::FAILURE
        }
    }
}
