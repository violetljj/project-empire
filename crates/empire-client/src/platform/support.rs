//! A portable build must be able to explain a failure *before* the HUD exists.
use empire_client_core::support::{self, Problem};

pub(crate) fn notify(problem: Problem) {
    let saved = support::record(problem);
    let mut message = String::from(problem.explanation());
    if saved {
        message.push_str(&format!("\n本地诊断：{}", support::SUMMARY));
    }
    eprintln!("{message}");
    #[cfg(all(windows, feature = "webview2-hud"))]
    if !support::unattended() {
        use windows::{
            Win32::UI::WindowsAndMessaging::{MB_ICONERROR, MB_OK, MessageBoxW},
            core::{PCWSTR, w},
        };
        let text: Vec<_> = message.encode_utf16().chain([0]).collect();
        // SAFETY: The text stays alive for the duration of the synchronous dialog.
        unsafe {
            let _ = MessageBoxW(
                None,
                PCWSTR(text.as_ptr()),
                w!("代号：帝国"),
                MB_OK | MB_ICONERROR,
            );
        }
    }
}

pub(crate) fn start() -> bool {
    if let Err(problem) = support::preflight() {
        notify(problem);
        return false;
    }
    if support::portable() {
        use std::sync::atomic::{AtomicBool, Ordering};
        static REPORTED: AtomicBool = AtomicBool::new(false);
        let old = std::panic::take_hook();
        std::panic::set_hook(Box::new(move |panic| {
            if !REPORTED.swap(true, Ordering::Relaxed) {
                let message = panic.payload_as_str().unwrap_or_default();
                let kind = if [
                    "wgpu",
                    "RenderDevice",
                    "No suitable GPU",
                    "GPU adapter",
                    "Vulkan",
                    "DirectX",
                ]
                .iter()
                .any(|name| message.contains(name))
                {
                    Problem::Graphics
                } else {
                    Problem::Interrupted
                };
                notify(kind);
            }
            // Normal local stderr diagnostics stay separate from the shareable summary.
            old(panic);
        }));
    }
    true
}
