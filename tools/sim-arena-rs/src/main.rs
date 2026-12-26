#![forbid(unsafe_code)]

// Keep the arena's many independent simulations off a shared process heap.
// The allocator is local to this offline CLI, not the client or the simulation API.
#[cfg(windows)]
#[global_allocator]
static ARENA_HEAP: mimalloc::MiMalloc = mimalloc::MiMalloc;

mod checkpoint;
mod cli;
mod endgame;
mod game;
mod lab;
mod profile;
mod report;
mod trial;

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
