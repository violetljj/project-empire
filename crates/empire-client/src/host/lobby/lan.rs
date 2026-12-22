//! The WebView sends the same LAN requests as the native regression fixture. One worker owns
//! the socket from connection through launch. Each attempt gets its own channels, so leaving
//! invalidates every in-flight reply (including an opening) without blocking Bevy on the network.
mod discovery;
#[cfg(debug_assertions)]
mod local_fixture;
mod relay;

use std::{
    io,
    sync::{
        Arc, OnceLock,
        atomic::{AtomicBool, Ordering},
        mpsc::{self, Receiver, RecvTimeoutError, Sender},
    },
    thread::{self, JoinHandle},
    time::Duration,
};

use empire_client_core::LobbyMailbox;
use empire_host::network::{LanLobby, LobbyUpdate, NetRoomConfigPatch};
use serde_json::{Value, json};

use super::super::{REGISTRY, Session};

type Running = (Session, Option<relay::Relay>);

#[derive(Default)]
pub(super) struct Lan {
    worker: Option<Worker>,
    discovery: Option<JoinHandle<Value>>,
    // This non-send resource lives through the match, not just the lobby UI.
    relay: Option<relay::Relay>,
}

struct Channels {
    requests: Sender<io::Result<Value>>,
    replies: Receiver<Value>,
}

struct Worker {
    cancelled: Arc<AtomicBool>,
    web: Option<Channels>,
    thread: Option<JoinHandle<io::Result<Option<Running>>>>,
}

impl Drop for Worker {
    fn drop(&mut self) {
        self.cancelled.store(true, Ordering::Relaxed);
        // The fixture must reap its picker. The web worker releases any owned relay
        // on its next poll, including when it is cancelled during setup.
        if self.web.is_none()
            && let Some(worker) = self.thread.take()
        {
            let _ = worker.join();
        }
    }
}

impl Worker {
    fn spawn(
        web: Option<Channels>,
        run: impl FnOnce(&AtomicBool) -> io::Result<Option<Running>> + Send + 'static,
    ) -> io::Result<Self> {
        let cancelled = Arc::new(AtomicBool::new(false));
        let flag = Arc::clone(&cancelled);
        let thread = thread::Builder::new()
            .name("empire-lan-picker".into())
            .spawn(move || run(&flag))?;
        Ok(Self {
            cancelled,
            web,
            thread: Some(thread),
        })
    }

    fn web(mut request: Value) -> io::Result<Self> {
        let (requests, receive) = mpsc::channel();
        let (send, replies) = mpsc::channel();
        let first = requests.clone();
        Self::spawn(Some(Channels { requests, replies }), move |cancelled| {
            let scope = request["scope"].as_str().unwrap_or("manual").to_owned();
            let owner = request["action"] == "create";
            let relay = match relay::prepare(&mut request, cancelled, |progress| {
                let _ = send.send(progress);
            }) {
                Ok(relay) => relay,
                Err(message) => {
                    let _ = send.send(failure(message, true));
                    return Ok(None);
                }
            };
            first.send(Ok(request)).map_err(io::Error::other)?;
            drop(first);
            let session = picker(
                &receive,
                |mut reply| {
                    if reply["type"] == "room" {
                        reply["scope"] = scope.clone().into();
                        reply["localOwner"] = (owner && relay.is_some()).into();
                    }
                    if let Some(owned) = &relay {
                        owned.enrich(&mut reply);
                    }
                    send.send(reply).map_err(io::Error::other)
                },
                false,
                cancelled,
            )?;
            Ok(session.map(|session| (session, relay)))
        })
    }
}

fn failure(message: &str, disconnected: bool) -> Value {
    json!({"type":"error", "message":message, "disconnected":disconnected, "version":version()})
}

fn version() -> &'static empire_host::network::Compatibility {
    static VERSION: OnceLock<empire_host::network::Compatibility> = OnceLock::new();
    VERSION.get_or_init(|| LanLobby::compatibility(REGISTRY))
}

// The bundled relay uses short Chinese explanations. Do not forward arbitrary diagnostic
// text (including URLs or tokens) from a different endpoint to the WebView.
fn rejection(message: &str) -> &str {
    if !message.is_empty()
        && message.len() <= 192
        && message
            .chars()
            .all(|c| matches!(c, '\u{4e00}'..='\u{9fff}' | '。' | '，' | '！' | '、'))
    {
        message
    } else {
        "中继未接受请求，请检查房间设置。"
    }
}

impl Lan {
    pub(super) fn fixture(launch: Value) -> io::Result<Self> {
        let worker = Worker::spawn(None, move |flag| {
            #[cfg(debug_assertions)]
            if launch["fixture"].get("localProbePort").is_some() {
                return Ok(
                    local_fixture::run(&launch["fixture"], flag)?.map(|session| (session, None))
                );
            }
            Ok(super::choose_lan(launch, flag)?.map(|session| (session, None)))
        })?;
        Ok(Self {
            worker: Some(worker),
            ..Self::default()
        })
    }

    pub(super) fn active(&self) -> bool {
        self.worker.is_some()
    }

    pub(super) fn request(&mut self, request: Value, mailbox: &mut LobbyMailbox) {
        if self
            .worker
            .as_ref()
            .is_some_and(|worker| worker.web.is_none())
        {
            return; // Only the fixture controls its native window.
        }
        match request["action"].as_str() {
            Some("version") => mailbox.reply(json!({"type":"version", "version":version()})),
            Some("discover") => {
                if !self.active() && self.discovery.is_none() {
                    let public = request["scope"] == "public";
                    self.discovery = thread::Builder::new()
                        .name("empire-discovery".into())
                        .spawn(move || discovery::list(public))
                        .ok();
                    if self.discovery.is_none() {
                        mailbox.reply(discovery::list(true));
                    }
                }
            }
            Some("leave") => {
                self.worker = None;
                mailbox.reply(json!({"type":"left"}));
            }
            Some("create" | "join") if !self.active() => match Worker::web(request) {
                Ok(worker) => self.worker = Some(worker),
                Err(_) => mailbox.reply(failure("无法启动联机，请重试。", true)),
            },
            Some("create" | "join") => mailbox.reply(failure("请先离开当前房间。", false)),
            Some("start" | "ready" | "seat" | "rules") => {
                let Some(web) = self.worker.as_ref().and_then(|worker| worker.web.as_ref()) else {
                    mailbox.reply(failure("请先加入房间。", true));
                    return;
                };
                if web.requests.send(Ok(request)).is_err() {
                    mailbox.reply(failure("连接已结束。", true));
                }
            }
            _ => mailbox.reply(failure("请选择创建或加入房间。", !self.active())),
        }
    }

    pub(super) fn update(&mut self, mailbox: &mut LobbyMailbox) -> Option<Session> {
        if self.discovery.as_ref().is_some_and(JoinHandle::is_finished)
            && let Some(scan) = self.discovery.take()
            && let Ok(reply) = scan.join()
            && !self.active()
        {
            mailbox.reply(reply);
        }
        let worker = self.worker.as_mut()?;
        let done = worker.thread.as_ref()?.is_finished();
        let mut disconnected = false;
        if let Some(web) = &worker.web {
            for reply in web.replies.try_iter() {
                disconnected |= reply["disconnected"] == true;
                mailbox.reply(reply);
            }
        }
        if !done {
            // A failed connect may still be dropping its runtime when the player retries.
            if disconnected {
                self.worker = None;
            }
            return None;
        }
        let result = worker.thread.take()?.join();
        self.worker = None;
        match result {
            Ok(Ok(Some((session, relay)))) => {
                self.relay = relay;
                Some(session)
            }
            Ok(Ok(None)) => None,
            _ => {
                let message = "无法启动联机对局，请重新连接。";
                mailbox.reply(failure(message, true));
                mailbox.start_error(message);
                None
            }
        }
    }
}

fn edit_room(room: &mut LanLobby, request: &Value) -> io::Result<()> {
    // Whitelist the fields this page may change; in particular, readiness is its own action.
    let change = if request["action"] == "seat" {
        json!({
            "type":"update_seat", "seatIndex":request["seat"], "civId":request["civId"],
            "team":request["team"], "occupant":request["occupant"],
            "aiDifficulty":request["aiDifficulty"],
        })
    } else {
        json!({"type":"update_room_config", "config":request["config"]})
    };
    room.edit(serde_json::from_value(change)?)
}

/// Only the fixture needs the final "started" notification. The live HUD navigates
/// when the host publishes the session. Never send WebSocket errors or raw packets:
/// those can contain the address supplied by the player or private reconnect data.
pub(super) fn picker(
    requests: &Receiver<io::Result<Value>>,
    mut emit: impl FnMut(Value) -> io::Result<()>,
    fixture: bool,
    cancelled: &AtomicBool,
) -> io::Result<Option<Session>> {
    let mut lobby: Option<LanLobby> = None;
    let mut transport = "";
    let mut awaiting_room = false;
    while !cancelled.load(Ordering::Relaxed) {
        // Commands following a join in this batch need the assigned seat first.
        if !awaiting_room {
            let wait = Duration::from_millis(if lobby.is_some() { 5 } else { 100 });
            match requests.recv_timeout(wait) {
                Ok(request) => {
                    let request = request?;
                    if let Some(room) = lobby.as_mut() {
                        let sent = match request["action"].as_str() {
                            Some("ready") => room.set_ready(request["ready"] == true),
                            Some("start") => room.start(),
                            Some("seat" | "rules") => edit_room(room, &request),
                            _ => return Err(io::Error::other("未知的联机请求")),
                        };
                        if sent.is_err() {
                            emit(failure("操作未送达，请重试。", false))?;
                        }
                    } else {
                        match connect(&request, cancelled) {
                            Ok((connected, route)) => {
                                transport = route;
                                lobby = Some(connected);
                                awaiting_room = true;
                            }
                            Err(message) => {
                                emit(failure(message, true))?;
                                if !fixture {
                                    return Ok(None);
                                }
                            }
                        }
                    }
                }
                Err(RecvTimeoutError::Timeout) => {}
                Err(RecvTimeoutError::Disconnected) => return Ok(None),
            }
        }
        let Some(room) = lobby.as_mut() else { continue };
        match room.poll(Duration::from_millis(10)) {
            Ok(LobbyUpdate::Idle) => {}
            Ok(LobbyUpdate::Changed) => {
                if let Some(status) = room.status() {
                    awaiting_room = false;
                    if fixture {
                        println!("EMPIRE_LAN_LOBBY seat={}", status.your_seat);
                    }
                    emit(
                        json!({"type":"room", "status":status, "transport":transport, "version":version()}),
                    )?;
                }
            }
            Ok(LobbyUpdate::Started) => {
                if cancelled.load(Ordering::Relaxed) {
                    return Ok(None);
                }
                let session = lobby.take().expect("started lobby is present").launch()?;
                if fixture {
                    emit(json!({"type":"started"}))?;
                }
                return Ok(Some(session));
            }
            Ok(LobbyUpdate::Rejected(message)) => {
                emit(failure(rejection(&message), awaiting_room))?;
                if awaiting_room {
                    lobby = None;
                }
            }
            Err(error) => {
                let message = LanLobby::rejection(&error).unwrap_or("与中继的连接已断开，请重试。");
                emit(failure(message, true))?;
                lobby = None;
            }
        }
        if lobby.is_none() {
            if !fixture {
                return Ok(None);
            }
            awaiting_room = false;
        }
    }
    Ok(None)
}

fn connect(
    request: &Value,
    cancelled: &AtomicBool,
) -> Result<(LanLobby, &'static str), &'static str> {
    let field = |key: &str| {
        request[key]
            .as_str()
            .map(str::trim)
            .filter(|value| !value.is_empty())
    };
    let endpoint = field("relay").ok_or("请填写中继地址。")?;
    let player = field("name").ok_or("请填写玩家名。")?.to_owned();
    let seat: Option<i32> =
        serde_json::from_value(request["seat"].clone()).map_err(|_| "请选择席位。")?;
    let open = |endpoint: &str| {
        if cancelled.load(Ordering::Relaxed) {
            return Err("已取消连接。");
        }
        let lobby = LanLobby::connect(endpoint.to_owned(), REGISTRY)
            .map_err(|e| LanLobby::rejection(&e).unwrap_or("无法连接中继，请检查地址。"))?;
        if cancelled.load(Ordering::Relaxed) {
            return Err("已取消连接。");
        }
        Ok(lobby)
    };
    if request["action"] == "create" {
        let seats =
            serde_json::from_value(request["seats"].clone()).map_err(|_| "请选择席位数。")?;
        let config: NetRoomConfigPatch =
            serde_json::from_value(request["config"].clone()).map_err(|_| "请检查地图设置。")?;
        let mut lobby = open(endpoint)?;
        if matches!(field("scope"), Some("lan" | "quick")) {
            lobby.mark_local_owner();
        }
        lobby
            .create(player, seats, seat.unwrap_or(0), config)
            .map_err(|_| "无法创建房间。")?;
        let route = if request["scope"] != "quick" {
            ""
        } else if request["direct"] == true {
            "prefer"
        } else {
            "relay"
        };
        Ok((lobby, route))
    } else {
        let code = field("code").ok_or("请填写房间号。")?.to_owned();
        let (mut lobby, route) = if request["scope"] == "quick" {
            let fallback = field("fallback");
            match (fallback, open(endpoint)) {
                (Some(url), Ok(mut direct)) => {
                    direct.prefer_direct(url.to_owned());
                    (direct, "direct")
                }
                (fallback, result) => {
                    let mut remote = match fallback {
                        Some(url) => open(url)?,
                        None => result?,
                    };
                    remote.mark_relay();
                    (remote, "relay")
                }
            }
        } else {
            (open(endpoint)?, "")
        };
        lobby
            .join(code, player, seat)
            .map_err(|_| "无法加入房间。")?;
        Ok((lobby, route))
    }
}

#[cfg(test)]
mod tests;
