use std::ffi::{OsStr, OsString};

use bevy::asset::AssetPlugin;

pub(crate) fn asset_plugin() -> AssetPlugin {
    configured(|name| std::env::var_os(name))
}

fn configured(read: impl Fn(&str) -> Option<OsString>) -> AssetPlugin {
    let watch = match read("EMPIRE_ASSET_WATCH").as_deref() {
        Some(value) if value == "0" => Some(false),
        Some(value) if value == "1" => Some(true),
        Some(value) => {
            eprintln!(
                "Invalid EMPIRE_ASSET_WATCH {value:?}, expected 0 or 1. Using the Bevy default."
            );
            None
        }
        None => {
            let review = read("EMPIRE_REVIEW_ASSET").is_some()
                || read("EMPIRE_SCENE").as_deref() == Some(OsStr::new("review"))
                || read("EMPIRE_HUD_REVIEW_SELECT").is_some();
            let page = read("EMPIRE_WEBVIEW2_PAGE");
            let automated = read("EMPIRE_PROBE_FPS").as_deref() == Some(OsStr::new("1"))
                || (page.as_deref() == Some(OsStr::new("prototype"))
                    && read("EMPIRE_WEBVIEW2_REPORT").is_some())
                || (page.as_deref() == Some(OsStr::new("stress"))
                    && read("EMPIRE_WEBVIEW2_STRESS").is_some());
            (!review && automated).then_some(false)
        }
    };
    AssetPlugin {
        watch_for_changes_override: watch,
        ..Default::default()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn setting(values: &[(&str, &str)]) -> Option<bool> {
        configured(|name| {
            values
                .iter()
                .find(|(key, _)| *key == name)
                .map(|(_, value)| OsString::from(value))
        })
        .watch_for_changes_override
    }

    #[test]
    fn automatic_runs_and_interactive_reviews_keep_distinct_defaults() {
        assert_eq!(setting(&[]), None);
        assert_eq!(setting(&[("EMPIRE_WINDOW_BACKGROUND", "1")]), None);
        assert_eq!(setting(&[("EMPIRE_PROBE_FPS", "1")]), Some(false));
        assert_eq!(setting(&[("EMPIRE_WEBVIEW2_REPORT", "report.json")]), None);
        assert_eq!(
            setting(&[
                ("EMPIRE_WEBVIEW2_PAGE", "prototype"),
                ("EMPIRE_WEBVIEW2_REPORT", "report.json")
            ]),
            Some(false)
        );
        assert_eq!(
            setting(&[
                ("EMPIRE_WEBVIEW2_PAGE", "stress"),
                ("EMPIRE_WEBVIEW2_STRESS", "stress.json")
            ]),
            Some(false)
        );
        assert_eq!(
            setting(&[("EMPIRE_SCENE", "review"), ("EMPIRE_PROBE_FPS", "1")]),
            None
        );
        assert_eq!(
            setting(&[
                ("EMPIRE_REVIEW_ASSET", "archer"),
                ("EMPIRE_WEBVIEW2_REPORT", "r")
            ]),
            None
        );
    }

    #[test]
    fn explicit_watch_overrides_the_automatic_policy() {
        assert_eq!(setting(&[("EMPIRE_ASSET_WATCH", "0")]), Some(false));
        assert_eq!(
            setting(&[("EMPIRE_ASSET_WATCH", "1"), ("EMPIRE_PROBE_FPS", "1")]),
            Some(true)
        );
        assert_eq!(setting(&[("EMPIRE_ASSET_WATCH", "invalid")]), None);
    }
}
