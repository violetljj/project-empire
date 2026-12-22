//! Address selection and lifetime of the private relay child. Only the initiating desktop
//! receives the owner endpoint; the invitation carries a separate guest path.
use serde_json::{Value, json};
use std::{
    env, fs,
    io::{self, BufRead, BufReader, Write},
    os::windows::process::CommandExt,
    path::PathBuf,
    process::{Child, Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc::{self, RecvTimeoutError},
    },
    thread,
    time::{Duration, Instant},
};

pub(super) struct Relay {
    child: Child,
    ready: Value,
}

impl Drop for Relay {
    fn drop(&mut self) {
        // EOF also covers a crash in the game. The connector is stopped by the relay before
        // it exits. Never block Bevy for a network timeout on a cancelled join.
        if let Some(mut input) = self.child.stdin.take()
            && self.ready.get("guestKey").is_some()
            && !thread::panicking()
        {
            // The host relay (not the direct guest helper) knows this is a
            // deliberate exit. Unwinding, like abrupt loss, sends only EOF.
            let _ = writeln!(input, "owner-left");
        }
        let deadline = Instant::now() + Duration::from_secs(3);
        while matches!(self.child.try_wait(), Ok(None)) && Instant::now() < deadline {
            thread::sleep(Duration::from_millis(20));
        }
        if !matches!(self.child.try_wait(), Ok(Some(_))) {
            let _ = self.child.kill();
            let _ = self.child.wait();
        }
    }
}

pub(super) fn valid_code(code: &str) -> bool {
    code.len() == 6
        && code
            .bytes()
            .all(|b| b.is_ascii_uppercase() || b.is_ascii_digit())
}

fn folder() -> Option<PathBuf> {
    Some(env::current_exe().ok()?.parent()?.join("relay"))
}

pub(super) fn public_endpoint() -> Option<String> {
    let endpoint = env::var("EMPIRE_PUBLIC_RELAY")
        .ok()
        .or_else(|| fs::read_to_string(folder()?.join("public.txt")).ok())?;
    let url = endpoint.trim();
    let rest = url.strip_prefix("wss://")?;
    let (host, path) = rest.split_once('/').unwrap_or((rest, ""));
    if !matches!(path, "" | "mp")
        || host.is_empty()
        || !host
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || b".-:[]".contains(&c))
    {
        return None;
    }
    Some(url.to_string())
}

fn parse_invite(value: &str) -> Option<(String, String)> {
    let mut fields = value.split(':');
    let domain = match fields.next()? {
        "EM1" => "trycloudflare.com",
        "EM2" => "lhr.life",
        _ => return None,
    };
    let (code, label, key) = (fields.next()?, fields.next()?, fields.next()?);
    let slug = if domain == "lhr.life" {
        label.strip_suffix(".app").unwrap_or(label)
    } else {
        label
    };
    if fields.next().is_some()
        || !valid_code(code)
        || !(1..=63).contains(&slug.len())
        || slug.starts_with('-')
        || slug.ends_with('-')
        || !slug
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
        || key.len() != 32
        || !key.bytes().all(|b| b.is_ascii_hexdigit())
    {
        return None;
    }
    Some((code.to_owned(), format!("wss://{label}.{domain}/{key}")))
}

fn command() -> io::Result<Command> {
    if let Some(dir) = folder().filter(|d| d.join("server.cjs").is_file()) {
        let mut cmd = Command::new(dir.join("node.exe"));
        cmd.current_dir(dir).arg("server.cjs");
        return Ok(cmd);
    }
    #[cfg(debug_assertions)]
    {
        let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        let mut cmd = Command::new("node.exe");
        cmd.current_dir(root)
            .args(["--import", "tsx", "tools/mp-server/src/embedded.ts"]);
        Ok(cmd)
    }
    #[cfg(not(debug_assertions))]
    Err(io::Error::new(
        io::ErrorKind::NotFound,
        "relay/server.cjs missing",
    ))
}

enum Mode<'a> {
    Lan,
    Public { ssh: bool, direct: bool },
    Peer(&'a str),
}

impl Relay {
    fn start(
        mode: Mode<'_>,
        cancelled: &AtomicBool,
        emit: &impl Fn(Value),
    ) -> Result<Self, &'static str> {
        let mut cmd = command().map_err(|_| "游戏缺少内置中继，请检查安装包。")?;
        let quick = matches!(mode, Mode::Public { .. });
        if let Mode::Public { ssh, direct } = mode {
            cmd.arg(if ssh { "--localhost-run" } else { "--quick" });
            if direct {
                cmd.arg("--direct");
            }
        } else if matches!(mode, Mode::Peer(_)) {
            cmd.arg("--join-peer");
        }
        let mut child = cmd
            .creation_flags(0x0800_0000)
            .env_remove("NODE_OPTIONS")
            .env_remove("NODE_PATH")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .map_err(|_| "无法启动内置中继，请检查安装包或使用手动地址。")?;
        let stdout = child.stdout.take().expect("piped relay stdout");
        let mut relay = Self {
            child,
            ready: Value::Null,
        };
        if let Mode::Peer(endpoint) = mode {
            // Only this pipe carries the invitation. Never put it in argv or a log.
            let stdin = relay.child.stdin.as_mut().expect("piped relay stdin");
            writeln!(stdin, "{}", json!({"url":endpoint})).map_err(|_| "直连助手已关闭。")?;
        }
        let (tx, rx) = mpsc::sync_channel(8);
        thread::Builder::new()
            .name("empire-relay-pipe".into())
            .spawn(move || {
                for line in BufReader::new(stdout).lines().map_while(Result::ok) {
                    let Ok(msg) = serde_json::from_str::<Value>(&line) else {
                        break;
                    };
                    if tx.send(msg).is_err() {
                        break;
                    }
                }
            })
            .map_err(|_| "无法读取内置中继状态。")?;
        let deadline = Instant::now() + Duration::from_secs(if quick { 210 } else { 20 });
        while !cancelled.load(Ordering::Relaxed) && Instant::now() < deadline {
            let msg = match rx.recv_timeout(Duration::from_millis(80)) {
                Ok(value) => value,
                Err(RecvTimeoutError::Timeout) => continue,
                Err(RecvTimeoutError::Disconnected) => {
                    return Err("内置中继已退出，请检查安装包。");
                }
            };
            if let Some(step) = msg["progress"].as_str() {
                let text = if step == "download" {
                    "首次下载并校验 Cloudflare 连接器（约 56 MB）…"
                } else {
                    "正在建立临时公网隧道…"
                };
                emit(json!({"type":"progress","message":text}));
                continue;
            }
            if let Some(error) = msg["error"].as_str() {
                return Err(match error {
                    "download" => "下载或校验连接器失败，请检查网络后重试。",
                    "busy" => "Cloudflare 限流，请改用 localhost.run 或稍后重试。",
                    "ssh" => {
                        "无法建立 localhost.run 隧道，请检查 Windows OpenSSH 与网络，或改用 Cloudflare。"
                    }
                    "tunnel" => "临时隧道未连通，请检查网络或改用其他中继。",
                    _ => "无法启动本机中继。",
                });
            }
            if msg["port"]
                .as_u64()
                .is_none_or(|p| !(1..=65535).contains(&p))
                || msg["ownerPath"]
                    .as_str()
                    .is_none_or(|p| !p.starts_with("/owner/"))
                || (quick && !msg["label"].is_string())
            {
                return Err("内置中继未就绪，请检查游戏版本。");
            }
            relay.ready = msg;
            return Ok(relay);
        }
        Err("已取消或等待中继超时。")
    }

    pub(super) fn enrich(&self, reply: &mut Value) {
        if reply["type"] != "room" || reply["localOwner"] != true {
            return;
        }
        if let Some(label) = self.ready["label"].as_str() {
            let key = self.ready["guestKey"].as_str().unwrap_or_default();
            let code = reply["status"]["room"]["roomCode"]
                .as_str()
                .unwrap_or_default();
            let prefix = if self.ready["ssh"] == true {
                "EM2"
            } else {
                "EM1"
            };
            reply["invite"] = format!("{prefix}:{code}:{label}:{key}").into();
        } else {
            reply["addresses"] = self.ready["addresses"].clone();
            reply["discoverable"] = self.ready["discoverable"].clone();
        }
    }

    fn endpoint(&self) -> String {
        format!(
            "ws://127.0.0.1:{}{}",
            self.ready["port"],
            self.ready["ownerPath"].as_str().unwrap_or_default()
        )
    }
}

pub(super) fn prepare(
    request: &mut Value,
    cancelled: &AtomicBool,
    emit: impl Fn(Value),
) -> Result<Option<Relay>, &'static str> {
    let create = request["action"] == "create";
    request["fallback"] = Value::Null;
    let direct = request["direct"] == true;
    let scope = request["scope"].as_str().unwrap_or("manual");
    let code = request["code"].as_str().unwrap_or_default().trim();
    let endpoint = match scope {
        "lan" | "quick" if create => {
            let mode = if scope == "quick" {
                Mode::Public {
                    ssh: request["provider"] == "localhost.run",
                    direct,
                }
            } else {
                Mode::Lan
            };
            let relay = Relay::start(mode, cancelled, &emit)?;
            request["relay"] = relay.endpoint().into();
            return Ok(Some(relay));
        }
        "quick" => {
            let (code, address) = parse_invite(code).ok_or("请粘贴完整的临时公网邀请码。")?;
            request["code"] = code.into();
            if direct {
                emit(
                    json!({"type":"progress","message":"正在尝试 P2P 直连，未连通将自动改用公网转发…"}),
                );
                if let Ok(helper) = Relay::start(Mode::Peer(&address), cancelled, &emit) {
                    request["relay"] = helper.endpoint().into();
                    request["fallback"] = address.into();
                    return Ok(Some(helper));
                }
                if cancelled.load(Ordering::Relaxed) {
                    return Err("已取消连接。");
                }
                emit(json!({"type":"progress","message":"直连未成功，正在使用公网转发…"}));
            }
            address
        }
        "lan" => super::discovery::resolve(request)?,
        "public" => public_endpoint().ok_or("没有预设公网中继，请使用临时邀请或手动地址。")?,
        "manual" => return Ok(None),
        _ => return Err("无效的联机方式。"),
    };
    request["relay"] = endpoint.into();
    Ok(None)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn invites_never_choose_an_arbitrary_endpoint() {
        let key = "0123456789abcdef0123456789abcdef";
        let invite = |label: &str| parse_invite(&format!("EM1:ABCD23:{label}:{key}"));
        let (code, address) = invite("mango-tree").expect("valid temporary invitation");
        assert_eq!(code, "ABCD23");
        assert_eq!(address, format!("wss://mango-tree.trycloudflare.com/{key}"));
        for invalid in [
            "",
            "other.domain",
            "/fake",
            "a@b",
            "bad:443",
            "host?",
            "#",
            "-",
        ] {
            assert!(invite(invalid).is_none());
        }
        assert!(parse_invite("EM1:ABCDEF:valid:1234").is_none());
        let (_, addr) = parse_invite(&format!("EM2:ABCD23:test.app:{key}")).expect("valid guest");
        assert_eq!(addr, format!("wss://test.app.lhr.life/{key}"));
        assert!(parse_invite(&format!("EM2:ABCD23:untrusted.com:{key}")).is_none());
    }
}
