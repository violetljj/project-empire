#![forbid(unsafe_code)]

mod checkpoint;
mod cli;
mod endgame;
mod game;
mod profile;
mod report;

use std::process::ExitCode;

fn main() -> ExitCode {
    match cli::run(std::env::args().skip(1)) {
        Ok(()) => ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("sim-arena: {message}");
            ExitCode::FAILURE
        }
    }
}
