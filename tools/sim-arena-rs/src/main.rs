#![forbid(unsafe_code)]

mod checkpoint;
mod cli;
mod endgame;
mod game;
mod lab;
mod profile;
mod report;

use std::process::ExitCode;

fn main() -> ExitCode {
    let mut args = std::env::args().skip(1).peekable();
    let result = if args.peek().map(String::as_str) == Some("lab") {
        lab::run()
    } else {
        cli::run(args)
    };
    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("sim-arena: {message}");
            ExitCode::FAILURE
        }
    }
}
