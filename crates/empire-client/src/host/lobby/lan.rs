//! The WebView sends the same LAN requests as the native regression fixture. One worker owns
//! the socket from connection through launch. Each attempt gets its own channels, so leaving
//! invalidates every in-flight reply (including an opening) without blocking Bevy on the network.
use std::{
    io,
    sync::{
        Arc,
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

#[derive(Default)]
pub(super) struct Lan(Option<Worker>);

struct Channels {
    requests: Sender<io::Result<Value>>,
    replies: Receiver<Value>,
}

struct Worker {
    cancelled: Arc<AtomicBool>,
    web: Option<Channels>,
    thread: Option<JoinHandle<io::Result<Option<Session>>>>,
}

impl Drop for Worker {
    fn drop(&mut self) {
        self.cancelled.store(true, Ordering::Relaxed);
        // The fixture owns a child process and must reap it. An abandoned web connection
        // has no subprocess; it ends on the next poll or bounded connect timeout.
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
        run: impl FnOnce(&AtomicBool) -> io::Result<Option<Session>> + Send + 'static,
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

    fn web(request: Value) -> io::Result<Self> {
        let (requests, receive) = mpsc::channel();
        let (send, replies) = mpsc::channel();
        requests.send(Ok(request)).map_err(io::Error::other)?;
        Self::spawn(Some(Channels { requests, replies }), move |cancelled| {
            picker(
                &receive,
                |reply| send.send(reply).map_err(io::Error::other),
                false,
                cancelled,
            )
        })
    }
}

fn failure(message: &str, disconnected: bool) -> Value {
    json!({"type":"error", "message":message, "disconnected":disconnected})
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
        Worker::spawn(None, move |flag| super::choose_lan(launch, flag))
            .map(|worker| Self(Some(worker)))
    }

    pub(super) fn active(&self) -> bool {
        self.0.is_some()
    }

    pub(super) fn request(&mut self, request: Value, mailbox: &mut LobbyMailbox) {
        if self.0.as_ref().is_some_and(|worker| worker.web.is_none()) {
            return; // Only the fixture controls its native window.
        }
        match request["action"].as_str() {
            Some("leave") => {
                self.0 = None;
                mailbox.reply(json!({"type":"left"}));
            }
            Some("create" | "join") if !self.active() => match Worker::web(request) {
                Ok(worker) => self.0 = Some(worker),
                Err(_) => mailbox.reply(failure("无法启动联机，请重试。", true)),
            },
            Some("create" | "join") => mailbox.reply(failure("请先离开当前房间。", false)),
            Some("start" | "ready") => {
                let Some(web) = self.0.as_ref().and_then(|worker| worker.web.as_ref()) else {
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
        let worker = self.0.as_mut()?;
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
                self.0 = None;
            }
            return None;
        }
        let result = worker.thread.take()?.join();
        self.0 = None;
        match result {
            Ok(Ok(session)) => session,
            _ => {
                let message = "无法启动联机对局，请重新连接。";
                mailbox.reply(failure(message, true));
                mailbox.start_error(message);
                None
            }
        }
    }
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
                            _ => return Err(io::Error::other("未知的联机请求")),
                        };
                        if sent.is_err() {
                            emit(failure("操作未送达，请重试。", false))?;
                        }
                    } else {
                        match connect(&request, cancelled) {
                            Ok(connected) => {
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
                        println!(
                            "EMPIRE_LAN_LOBBY code={} seat={}",
                            status.room.room_code, status.your_seat
                        );
                    }
                    emit(json!({"type":"room", "status":status}))?;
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
            Err(_) => {
                emit(failure("与中继的连接已断开，请重试。", true))?;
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

fn connect(request: &Value, cancelled: &AtomicBool) -> Result<LanLobby, &'static str> {
    let field = |key: &str| {
        request[key]
            .as_str()
            .map(str::trim)
            .filter(|value| !value.is_empty())
    };
    let endpoint = field("relay").ok_or("请填写中继地址。")?;
    let player = field("name").ok_or("请填写玩家名。")?.to_owned();
    let seat = serde_json::from_value(request["seat"].clone()).map_err(|_| "请选择席位。")?;
    let open = || {
        let lobby = LanLobby::connect(endpoint.to_owned(), REGISTRY)
            .map_err(|_| "无法连接中继，请检查地址。")?;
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
        let mut lobby = open()?;
        lobby
            .create(player, seats, seat, config)
            .map_err(|_| "无法创建房间。")?;
        Ok(lobby)
    } else {
        let code = field("code").ok_or("请填写房间号。")?.to_owned();
        let mut lobby = open()?;
        lobby
            .join(code, player, seat)
            .map_err(|_| "无法加入房间。")?;
        Ok(lobby)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn invalid_join_can_retry_without_echoing_the_relay() -> io::Result<()> {
        let (sender, requests) = mpsc::channel();
        let endpoint = "ws://127.0.0.1/?secret=private";
        sender
            .send(Ok(json!({
                "action":"join", "name":"测试", "seat":1, "relay":endpoint, "code":" "
            })))
            .map_err(io::Error::other)?;
        drop(sender);
        let mut replies = Vec::new();
        let session = picker(
            &requests,
            |reply| {
                replies.push(reply);
                Ok(())
            },
            false,
            &AtomicBool::new(false),
        )?;
        assert!(session.is_none());
        assert_eq!(replies, [failure("请填写房间号。", true)]);
        assert!(!rejection(endpoint).contains("private"));
        assert_eq!(rejection("房间不存在。"), "房间不存在。");
        Ok(())
    }
}
