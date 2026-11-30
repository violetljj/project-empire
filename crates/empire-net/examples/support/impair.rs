use std::{
    collections::VecDeque,
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    time::Duration,
};

use futures_util::{Sink, SinkExt, Stream, StreamExt};
use serde_json::Value;
use tokio::{
    net::{TcpListener, TcpStream},
    task::JoinHandle,
    time::{Instant, sleep_until},
};
use tokio_tungstenite::{
    accept_async, connect_async,
    tungstenite::{Error, Message},
};

const LOST_TURN: u64 = 12;
const CUT_TURN: u64 = 32;

#[derive(Default)]
pub struct Faults {
    pub lost_frame: AtomicBool,
    pub cut_socket: AtomicBool,
}

pub struct Proxy {
    pub address: String,
    pub faults: Arc<Faults>,
    worker: JoinHandle<()>,
}

impl Proxy {
    pub async fn start(relay: String) -> std::io::Result<Self> {
        let listener = TcpListener::bind("127.0.0.1:0").await?;
        let address = format!("ws://{}", listener.local_addr()?);
        let faults = Arc::new(Faults::default());
        let worker = {
            let faults = faults.clone();
            tokio::spawn(async move {
                while let Ok((socket, _)) = listener.accept().await {
                    tokio::spawn(connect(socket, relay.clone(), faults.clone()));
                }
            })
        };
        Ok(Self {
            address,
            faults,
            worker,
        })
    }
}

impl Drop for Proxy {
    fn drop(&mut self) {
        self.worker.abort();
    }
}

async fn connect(socket: TcpStream, relay: String, faults: Arc<Faults>) {
    let Ok(peer) = accept_async(socket).await else {
        return;
    };
    let Ok((relay, _)) = connect_async(relay).await else {
        return;
    };
    let (peer_out, peer_in) = peer.split();
    let (relay_out, relay_in) = relay.split();
    tokio::select! {
        _ = pipe(peer_in, relay_out, None, 37) => {},
        _ = pipe(relay_in, peer_out, Some(faults), 89) => {},
    }
}

async fn pipe(
    mut reader: impl Stream<Item = Result<Message, Error>> + Unpin,
    mut writer: impl Sink<Message, Error = Error> + Unpin,
    faults: Option<Arc<Faults>>,
    mut sequence: u64,
) {
    let mut queue = VecDeque::<(Instant, Message)>::new();
    loop {
        let due = queue.front().map(|(deadline, _)| *deadline);
        tokio::select! {
            biased;
            () = wait_until(due) => {
                let (_, message) = queue.pop_front().expect("scheduled frame");
                if writer.send(message).await.is_err() { return; }
            }
            frame = reader.next() => {
                let Some(Ok(frame)) = frame else { return; };
                if frame.is_close() { return; }
                if let Some(turn) = turn_number(&frame).filter(|_| faults.is_some()) {
                    let Some(faults) = &faults else { unreachable!(); };
                    if turn == LOST_TURN && !faults.lost_frame.swap(true, Ordering::SeqCst) { continue; }
                    if turn == CUT_TURN && !faults.cut_socket.swap(true, Ordering::SeqCst) { return; }
                }
                sequence = sequence.wrapping_add(73);
                let deadline = Instant::now() + Duration::from_millis(100 + sequence % 201);
                let ordered = queue.back().map_or(deadline, |(previous, _)| deadline.max(*previous));
                queue.push_back((ordered, frame));
            }
        }
    }
}

async fn wait_until(deadline: Option<Instant>) {
    if let Some(deadline) = deadline {
        sleep_until(deadline).await;
    } else {
        std::future::pending::<()>().await;
    }
}

fn turn_number(frame: &Message) -> Option<u64> {
    let Message::Text(text) = frame else {
        return None;
    };
    let value: Value = serde_json::from_str(text).ok()?;
    if value["type"] != "turn_bundle" {
        return None;
    }
    value["bundle"]["turn"].as_u64()
}
