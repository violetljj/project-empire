//! Only fixed categories and build fingerprints enter the support report.
//! Never copy an error string, a command, player input, paths, or a URL into it.
use serde_json::Value;
use std::{
    fs,
    path::{Path, PathBuf},
    sync::OnceLock,
};

pub const SUMMARY: &str = r"%APPDATA%\ProjectEmpire\diagnostics\latest.txt";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Problem {
    Package,
    Hud,
    Runtime,
    Data,
    Graphics,
    Interrupted,
    Bc7,
}

impl Problem {
    pub fn explanation(self) -> &'static str {
        match self {
            Self::Package => {
                "P01 · 安装清单不完整。请把整个便携 ZIP 解压到新目录，不要只移动主程序。"
            }
            Self::Hud => {
                "P02 · 界面文件缺失或大小不符。请运行随包的“检查安装.cmd”，再从同一版 ZIP 恢复文件。"
            }
            Self::Runtime => {
                "P03 · 无法打开游戏界面。请检查 Microsoft Edge WebView2 Runtime 和个人目录写入权限，修复运行时后重启游戏。"
            }
            Self::Data => {
                "P04 · 游戏资源不完整。请运行“检查安装.cmd”，核对音频、材质和模型；不要覆盖存档。"
            }
            Self::Graphics => {
                "P05 · 图形设备初始化或渲染失败。请更新显卡驱动，重启后尝试随包的“兼容启动.cmd”。"
            }
            Self::Interrupted => {
                "P06 · 游戏意外中断。请先检查安装，重新启动，从最近的完好存档继续。"
            }
            Self::Bc7 => {
                "P07 · 当前显卡或图形后端不支持 BC7 贴图。请将带 PNG 回退的通用版解压到新目录并从那里启动；兼容启动不能补回专版中省略的贴图。"
            }
        }
    }
}

fn root() -> Option<PathBuf> {
    std::env::current_exe()
        .ok()?
        .parent()
        .map(Path::to_path_buf)
}

pub fn portable() -> bool {
    static PACKAGED: OnceLock<bool> = OnceLock::new();
    *PACKAGED.get_or_init(|| {
        root().is_some_and(|dir| {
            dir.join("support/version.json").is_file()
                || (!cfg!(any(feature = "desktop-dev", debug_assertions))
                    && (dir.join("hud").exists()
                        || dir.join("assets").exists()
                        || !Path::new(env!("CARGO_MANIFEST_DIR"))
                            .join("../empire-hud/src/webview/web/index.html")
                            .is_file()))
        })
    })
}

/// Allow passive hit-test receipts and a no-activation test window, never
/// arbitrary game-state injection. Normal portable launches do not opt in.
pub fn probe_window() -> bool {
    std::env::var("EMPIRE_WINDOW_BACKGROUND").as_deref() == Ok("1")
        && (cfg!(debug_assertions)
            || (std::env::var("EMPIRE_PORTABLE_SMOKE").as_deref() == Ok("1") && portable()))
}

pub fn probe_ui() -> bool {
    std::env::var("EMPIRE_PROBE_UI").as_deref() == Ok("1")
        && (cfg!(debug_assertions) || probe_window())
}

fn version(dir: &Path) -> Option<Value> {
    let path = dir.join("support/version.json");
    if fs::metadata(&path).ok()?.len() > 512 * 1024 {
        return None;
    }
    let v: Value = serde_json::from_slice(&fs::read(path).ok()?).ok()?;
    (v.get("schema")?.as_u64()? == 1).then_some(v)
}

fn build_id(v: &Value) -> Option<String> {
    let short = |key: &str, len| {
        let s = v.get(key)?.as_str()?;
        (s.len() == len && s.bytes().all(|b| b.is_ascii_hexdigit())).then(|| &s[..12])
    };
    let revision = short("revision", 40)?;
    let label = if v.get("dirty")?.as_bool()? {
        "+未提交"
    } else {
        ""
    };
    let exe = short("executableSha256", 64)?;
    let payload = short("payloadSha256", 64)?;
    Some(format!("{revision}{label} · EXE {exe} · 内容 {payload}"))
}

pub fn identity() -> &'static str {
    static BUILD: OnceLock<String> = OnceLock::new();
    BUILD.get_or_init(|| {
        root()
            .and_then(|dir| version(&dir))
            .as_ref()
            .and_then(build_id)
            .unwrap_or_else(|| {
                if portable() {
                    "便携版 · 清单无法读取"
                } else {
                    "本地开发版 · 无随包指纹"
                }
                .into()
            })
    })
}

const ESSENTIAL: &[&str] = &[
    "hud/lobby.html",
    "hud/index.html",
    "hud/hud.js",
    "hud/lobby.js",
    "ui/fonts/empire-serif.woff2",
    "assets/texture-formats.json",
    "assets/audio/manifest.json",
    "assets/audio/music/cues.json",
];

/// Pay only a metadata lookup per HUD dependency and essential data catalogue.
/// Larger assets and byte-level checks belong to the offline checker.
fn inspect(dir: &Path, v: &Value) -> Result<(), Problem> {
    let start = v
        .get("startup")
        .and_then(Value::as_object)
        .ok_or(Problem::Package)?;
    if start.len() > 1024
        || !ESSENTIAL.iter().all(|&file| start.contains_key(file))
        || build_id(v).is_none()
    {
        return Err(Problem::Package);
    }
    for (name, expected) in start {
        if !ESSENTIAL.contains(&name.as_str())
            && !(name.starts_with("hud/")
                && name.split('/').all(|s| {
                    !s.is_empty()
                        && s != "."
                        && s != ".."
                        && s.bytes()
                            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_' | b'.'))
                }))
        {
            return Err(Problem::Package);
        }
        expected
            .as_u64()
            .filter(|n| *n > 0)
            .ok_or(Problem::Package)?;
    }
    for (name, expected) in start {
        let n = expected.as_u64().ok_or(Problem::Package)?;
        if !dir
            .join(name)
            .metadata()
            .is_ok_and(|m| m.is_file() && m.len() == n)
        {
            return Err(if name.starts_with("assets/") {
                Problem::Data
            } else {
                Problem::Hud
            });
        }
    }
    Ok(())
}

pub fn preflight() -> Result<(), Problem> {
    if !portable() {
        return Ok(());
    }
    let dir = root().ok_or(Problem::Package)?;
    let v = version(&dir).ok_or(Problem::Package)?;
    inspect(&dir, &v)
}

/// Only the running executable's own release profile can require BC7. A lab
/// asset root, missing renderer or unversioned checkout is not a hardware test.
pub fn texture_preflight(assets: &Path, bc: Option<bool>) -> Result<(), Problem> {
    root().map_or(Ok(()), |dir| texture_profile(&dir, assets, bc))
}

fn texture_profile(dir: &Path, assets: &Path, bc: Option<bool>) -> Result<(), Problem> {
    if bc == Some(false)
        && dir.join("assets") == assets
        && version(dir).is_some_and(|v| v["profile"] == "bc7")
    {
        return Err(Problem::Bc7);
    }
    Ok(())
}

pub fn failure_summary(problem: Problem) -> String {
    format!(
        "代号：帝国 · 本地诊断\n{}\n构建：{}\n桌面规则：{}\n系统：{} / {}\n",
        problem.explanation(),
        identity(),
        empire_host::network::desktop_rules(),
        std::env::consts::OS,
        std::env::consts::ARCH
    )
}

pub fn record(problem: Problem) -> bool {
    if !portable() {
        return false;
    }
    let Some(profile) = std::env::var_os("APPDATA").filter(|p| !p.is_empty()) else {
        return false;
    };
    let folder = PathBuf::from(profile).join("ProjectEmpire/diagnostics");
    fs::create_dir_all(&folder)
        .and_then(|()| {
            empire_host::replay::FileSaves::write(
                &folder.join("latest.txt"),
                failure_summary(problem).as_bytes(),
            )
        })
        .is_ok()
}

pub fn unattended() -> bool {
    cfg!(test)
        || [
            "EMPIRE_WINDOW_BACKGROUND",
            "EMPIRE_MATCH_PROBE",
            "EMPIRE_PROBE_UI",
            "EMPIRE_FREEZE_AT",
            "EMPIRE_WEBVIEW2_REPORT",
            "EMPIRE_WEBVIEW2_STRESS",
            "EMPIRE_NO_DIALOG",
        ]
        .iter()
        .any(|k| std::env::var_os(k).is_some())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    fn sample() -> Value {
        json!({"revision":"a".repeat(40),"dirty":true,
            "executableSha256":"b".repeat(64),"payloadSha256":"c".repeat(64),
            "invite":"104923/NeverInclude","startup":ESSENTIAL.iter().map(|&k|(k,1)).collect::<std::collections::BTreeMap<_,_>>()})
    }

    #[test]
    fn only_an_explicit_bc_release_needs_the_capability() {
        let dir = std::env::temp_dir().join(format!("帝国 BC7-{}", std::process::id()));
        fs::create_dir(&dir).unwrap();
        fs::create_dir(dir.join("support")).unwrap();
        let file = dir.join("support/version.json");
        let root = dir.join("assets");
        let missing = texture_profile(&dir, &root, Some(false));
        fs::write(&file, br#"{"schema":1,"profile":"universal"}"#).unwrap();
        let universal = texture_profile(&dir, &root, Some(false));
        fs::write(&file, br#"{"schema":1,"profile":"bc7"}"#).unwrap();
        let lab = texture_profile(&dir, &dir.join("lab/assets"), Some(false));
        let variants = [None, Some(true), Some(false)].map(|bc| texture_profile(&dir, &root, bc));
        fs::remove_file(file).unwrap();
        fs::remove_dir(dir.join("support")).unwrap();
        fs::remove_dir(dir).unwrap();
        assert_eq!([missing, universal, lab], [Ok(()); 3]);
        assert_eq!(variants, [Ok(()), Ok(()), Err(Problem::Bc7)]);
    }

    #[test]
    fn never_interpolate_untrusted_strings_into_feedback() {
        let mut v = sample();
        let label = build_id(&v).unwrap();
        assert!(label.contains("未提交"));
        assert!(!label.contains("104923"));
        v["revision"] = json!(r"C:\Users\tester\Downloads\EmpireProfile123");
        assert!(build_id(&v).is_none());
        v["revision"] = json!("房".repeat(40));
        assert!(build_id(&v).is_none());
    }

    #[test]
    fn missing_dependencies_and_a_traversing_manifest_are_distinct_failures() {
        let mut v = sample();
        let dir = Path::new("missing-portable-fixture");
        assert!(matches!(
            inspect(dir, &v),
            Err(Problem::Data | Problem::Hud)
        ));
        v["startup"]["../bad"] = json!(1);
        assert_eq!(inspect(dir, &v), Err(Problem::Package));
        v["startup"] = json!({});
        assert_eq!(inspect(dir, &v), Err(Problem::Package));
    }
}
