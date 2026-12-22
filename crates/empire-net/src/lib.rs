#![forbid(unsafe_code)]
//! A desktop peer for the existing Project Empire WebSocket relay.

mod client;
mod relay;
mod turns;

use empire_contracts::generated::{LockstepTurnBundle, NetRoomState, NetSeatState, SimCommand};
use thiserror::Error;

pub use client::{ClientEvent, ClientTimeouts, LockstepClient, ReconnectCredential};

#[derive(Debug, Error)]
pub enum NetError {
    #[error("WebSocket: {0}")]
    WebSocket(#[from] Box<tokio_tungstenite::tungstenite::Error>),
    #[error("relay closed the WebSocket")]
    Closed,
    #[error("timed out waiting for {0}")]
    Timeout(&'static str),
    #[error("relay message: {0}")]
    Json(#[from] serde_json::Error),
    #[error("relay protocol: {0}")]
    Protocol(&'static str),
    #[error("relay rejected request ({code}): {message}")]
    Rejected { code: String, message: String },
    #[error(
        "expected turn {expected_turn} at tick {expected_tick}, received turn {turn} at tick {tick}"
    )]
    TurnGap {
        expected_turn: u32,
        expected_tick: u32,
        turn: u32,
        tick: u32,
    },
    #[error("{0}")]
    InvalidInput(&'static str),
    #[error("simulation host: {0}")]
    Sink(#[source] Box<dyn std::error::Error + Send + Sync>),
}

/// The simulation host receives only ordered, authoritative ticks. A reconnect
/// normally resets the same map and roster and replays the entire history.
pub trait TurnSink {
    type Error: std::error::Error + Send + Sync + 'static;

    fn reset(
        &mut self,
        room: &NetRoomState,
        initial_seats: &[NetSeatState],
        your_seat: i32,
    ) -> Result<(), Self::Error>;

    /// Apply commands at `tick` and return the state hash after that tick.
    /// Commands belong to the first tick of each turn, in relay order.
    fn step(&mut self, tick: u32, commands: &[SimCommand]) -> Result<u32, Self::Error>;

    /// On automatic reconnect only, return the number of whole, committed
    /// turns already represented by this sink. Opt in only when the opening,
    /// local identity, **every** command and the exact simulation boundary match
    /// the verified history. Never count predicted ticks or pending input.
    /// Zero requests a fresh reset; a retained prefix gets no duplicate calls
    /// to `step` or `committed`. The send window is always rebuilt from scratch.
    fn reusable_prefix(
        &self,
        _room: &NetRoomState,
        _initial_seats: &[NetSeatState],
        _your_seat: i32,
        _author: &str,
        _history: &[LockstepTurnBundle],
    ) -> usize {
        0
    }

    /// Called once before replaying a reconnect snapshot. Report progress via
    /// `committed`, not wall time: the cost of a turn varies over the match.
    fn restoring(&mut self, _total_turns: u32) {}

    /// Invoked after each simulated bundle, including new history on reconnect.
    fn committed(&mut self, _bundle: &LockstepTurnBundle) {}
}
