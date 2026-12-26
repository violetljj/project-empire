use std::{
    path::PathBuf,
    sync::mpsc::{self, Receiver, Sender, TryRecvError},
};

use webview2_com::{
    CoTaskMemPWSTR, CreateCoreWebView2CompositionControllerCompletedHandler,
    CreateCoreWebView2EnvironmentCompletedHandler, Microsoft::Web::WebView2::Win32::*,
    NavigationCompletedEventHandler, NavigationStartingEventHandler,
    NewWindowRequestedEventHandler, ProcessFailedEventHandler, WebMessageReceivedEventHandler,
};
use windows::{
    Win32::{
        Foundation::{E_FAIL, E_POINTER, HWND, RECT},
        Graphics::DirectComposition::{
            DCompositionCreateDevice2, IDCompositionDevice, IDCompositionTarget,
        },
        System::Com::{COINIT_APARTMENTTHREADED, CoInitializeEx, CoUninitialize},
        UI::WindowsAndMessaging::GetClientRect,
    },
    core::{Error, HSTRING, IUnknown, Interface, PCWSTR, PWSTR, Result},
};

use super::{
    bridge::HudMessage,
    keeper::PaintKeeper,
    pointer::{PointerHook, Regions},
};

const PROTOTYPE_PAGE: &str = include_str!("hud.html");
const STRESS_PAGE: &str = include_str!("stress.html");
/// The battlefield HUD, a page in `web/` served from the `hud.empire` host.
const BATTLEFIELD_URL: &str = "https://hud.empire/index.html";
/// The skirmish lobby, including the map painting during battlefield preparation.
const LOBBY_URL: &str = "https://hud.empire/lobby.html";

enum Page {
    Url(&'static str),
    Html(&'static str),
}

/// The battlefield HUD or the lobby; `EMPIRE_WEBVIEW2_PAGE=stress` loads the hit-routing stress page
/// (`stress.rs`) and `prototype` the TASK-218 prototype panel that `measure.ps1` drives.
fn page(lobby: bool) -> Page {
    match std::env::var("EMPIRE_WEBVIEW2_PAGE").as_deref() {
        Ok("stress") => Page::Html(STRESS_PAGE),
        Ok("prototype") => Page::Html(PROTOTYPE_PAGE),
        _ if lobby => Page::Url(LOBBY_URL),
        _ => Page::Url(BATTLEFIELD_URL),
    }
}

/// Virtual hosts the HUD reads from: its own page, styles and script; the shared interface art,
/// textures and fonts (reused as they are); and the client's assets, for rendered portraits.
/// A packaged build keeps them beside the executable (`hud/`, `ui/`, `assets/`); a development build
/// reads them from the source tree.
fn hosts() -> [(&'static str, PathBuf); 3] {
    let crate_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let beside = std::env::current_exe().ok().and_then(|exe| exe.parent().map(PathBuf::from));
    let pick = |name: &str, source: PathBuf| {
        beside.as_ref().map(|dir| dir.join(name)).filter(|dir| dir.is_dir()).unwrap_or(source)
    };
    let assets = std::env::var_os("BEVY_ASSET_ROOT").map_or_else(
        || pick("assets", crate_dir.join("../empire-client/assets")),
        |root| PathBuf::from(root).join("assets"),
    );
    [
        ("hud.empire", pick("hud", crate_dir.join("src/webview/web"))),
        ("ui.empire", pick("ui", crate_dir.join("../../packages/assets-gen/interface"))),
        ("assets.empire", assets),
    ]
}

/// The folder the battlefield page is served from; edits to it reload the page in development builds.
pub(super) fn page_folder() -> PathBuf {
    hosts()[0].1.clone()
}

/// CSS height the battlefield HUD lays out on (the browser HUD was drawn for 1280×800).
const HUD_CANVAS_HEIGHT: f64 = 900.0;

/// `EMPIRE_WEBVIEW2_SCALE=1.5` renders the page as on a 150% display, whatever this monitor's scale.
fn scale_override() -> Option<f64> {
    std::env::var("EMPIRE_WEBVIEW2_SCALE").ok()?.parse().ok().filter(|scale: &f64| *scale > 0.0)
}

struct Apartment;

impl Apartment {
    fn initialize() -> Result<Self> {
        // Constructed and dropped by the main-thread Bevy system, where Win32 pumps the STA.
        unsafe {
            CoInitializeEx(None, COINIT_APARTMENTTHREADED).ok()?;
        }
        Ok(Self)
    }
}

impl Drop for Apartment {
    fn drop(&mut self) {
        unsafe {
            CoUninitialize();
        }
    }
}

pub(super) struct Pending {
    done: Receiver<Result<ICoreWebView2CompositionController>>,
    signals: Receiver<HudMessage>,
    message_outbox: Sender<HudMessage>,
    apartment: Apartment,
}

impl Pending {
    pub(super) fn start(hwnd: HWND) -> Result<Self> {
        let apartment = Apartment::initialize()?;
        let (outbox, done) = mpsc::channel();
        let (message_outbox, signals) = mpsc::channel();
        let profile = std::env::var_os("EMPIRE_WEBVIEW2_DATA_DIR")
            .map(PathBuf::from)
            .unwrap_or_else(|| {
                let local = std::env::var_os("LOCALAPPDATA")
                    .map(PathBuf::from)
                    .unwrap_or_else(std::env::temp_dir);
                local.join("ProjectEmpire").join("webview2")
            });
        let profile = HSTRING::from(profile.as_os_str());
        let callback =
            CreateCoreWebView2EnvironmentCompletedHandler::create(Box::new(move |code, env| {
                let controller_sender = outbox.clone();
                let result = (|| {
                    code?;
                    let env = env.ok_or_else(|| Error::from(E_POINTER))?;
                    let browser = env.cast::<ICoreWebView2Environment3>()?;
                    let mut version = PWSTR::null();
                    unsafe {
                        env.BrowserVersionString(&mut version)?;
                    }
                    bevy::log::info!(target: "empire_client::hud::webview::native", "WebView2 HUD runtime {}", CoTaskMemPWSTR::from(version));
                    let callback = CreateCoreWebView2CompositionControllerCompletedHandler::create(
                        Box::new(move |code, composition| {
                            let _ =
                                controller_sender.send(code.and_then(|()| {
                                    composition.ok_or_else(|| Error::from(E_POINTER))
                                }));
                            Ok(())
                        }),
                    );
                    // Returning to the Winit event loop lets the COM callbacks finish asynchronously.
                    unsafe { browser.CreateCoreWebView2CompositionController(hwnd, &callback) }
                })();
                if let Err(error) = result {
                    let _ = outbox.send(Err(error));
                }
                Ok(())
            }));
        // The HUD is transparent and mostly static. Under 3D load its GPU
        // compositor can queue several frames *after* a click has reached JS.
        // Isolate only this WebView's composition, not the game or the desktop.
        let options: ICoreWebView2EnvironmentOptions =
            webview2_com::CoreWebView2EnvironmentOptions::default().into();
        unsafe {
            if std::env::var("EMPIRE_WEBVIEW2_GPU").as_deref() != Ok("1") {
                options.SetAdditionalBrowserArguments(windows::core::w!(
                    "--disable-gpu-compositing"
                ))?;
            }
            CreateCoreWebView2EnvironmentWithOptions(PCWSTR::null(), &profile, &options, &callback)?;
        }
        Ok(Self {
            done,
            signals,
            message_outbox,
            apartment,
        })
    }

    pub(super) fn ready(&self) -> Option<Result<ICoreWebView2CompositionController>> {
        match self.done.try_recv() {
            Ok(result) => Some(result),
            Err(TryRecvError::Empty) => None,
            Err(TryRecvError::Disconnected) => Some(Err(Error::new(
                E_FAIL,
                "WebView2 controller creation did not complete",
            ))),
        }
    }

    pub(super) fn connect(
        self,
        hwnd: HWND,
        composition: ICoreWebView2CompositionController,
        lobby: bool,
        wake_menu: impl Fn() + 'static,
    ) -> Result<Active> {
        // `windows::core::Interface` validates that the same composition controller also supports
        // the resize, focus and background interfaces. Every COM call remains in this STA.
        let controller = Controller(composition.cast()?);
        let regions = Regions::default();
        let (device, target, webview, bounds) = unsafe {
            let device: IDCompositionDevice = DCompositionCreateDevice2(None::<&IUnknown>)?;
            let target = device.CreateTargetForHwnd(hwnd, true)?;
            let visual = device.CreateVisual()?;
            target.SetRoot(&visual)?;
            composition.SetRootVisualTarget(&visual.cast::<IUnknown>()?)?;
            device.Commit()?;

            controller
                .0
                .cast::<ICoreWebView2Controller2>()?
                .SetDefaultBackgroundColor(COREWEBVIEW2_COLOR {
                    A: 0,
                    R: 0,
                    G: 0,
                    B: 0,
                })?;
            // The page's scale is set on every resize (Active::resize), not by the monitor alone.
            controller.0.cast::<ICoreWebView2Controller3>()?.SetShouldDetectMonitorScaleChanges(false)?;
            let mut bounds = RECT::default();
            GetClientRect(hwnd, &mut bounds)?;
            controller.0.SetBounds(bounds)?;
            controller.0.SetIsVisible(true)?;
            let webview = controller.0.CoreWebView2()?;
            let mapped = webview.cast::<ICoreWebView2_3>()?;
            for (host, folder) in hosts() {
                mapped.SetVirtualHostNameToFolderMapping(
                    &HSTRING::from(host),
                    &HSTRING::from(folder.as_os_str()),
                    COREWEBVIEW2_HOST_RESOURCE_ACCESS_KIND_ALLOW,
                )?;
            }
            let settings = webview.Settings()?;
            settings.SetAreDefaultContextMenusEnabled(false)?;
            settings.SetAreDevToolsEnabled(false)?;
            settings.SetIsZoomControlEnabled(false)?;
            settings.SetIsWebMessageEnabled(true)?;

            let mut token = 0;
            let failed = self.message_outbox.clone();
            webview.add_ProcessFailed(
                &ProcessFailedEventHandler::create(Box::new(move |_, _| {
                    bevy::log::warn!(target: "empire_client::hud::webview::native", "WebView2 HUD process failed; reloading the page");
                    let _ = failed.send(HudMessage::Crashed);
                    Ok(())
                })),
                &mut token,
            )?;
            let routed = regions.clone();
            webview.add_WebMessageReceived(
                &WebMessageReceivedEventHandler::create(Box::new(move |_, args| {
                    if let Some(args) = args {
                        let mut message = PWSTR::null();
                        args.WebMessageAsJson(&mut message)?;
                        if let Some(message) =
                            HudMessage::decode(&CoTaskMemPWSTR::from(message).to_string())
                        {
                            // Same UI thread as the mouse hook: the next mouse message already
                            // sees the new layout.
                            if let (Some(rects), Ok(mut current)) = (message.regions(), routed.lock()) {
                                *current = rects;
                            }
                            if self.message_outbox.send(message).is_ok() {
                                wake_menu();
                            }
                        }
                    }
                    Ok(())
                })),
                &mut token,
            )?;
            webview.add_NavigationStarting(
                &NavigationStartingEventHandler::create(Box::new(|_, args| {
                    if let Some(args) = args {
                        let mut uri = PWSTR::null();
                        args.Uri(&mut uri)?;
                        let uri = CoTaskMemPWSTR::from(uri).to_string();
                        let local = uri == "about:blank" || uri.starts_with("data:text/html") || uri.starts_with("https://hud.empire/");
                        bevy::log::debug!(target: "empire_client::hud::webview::native",
                            "WebView2 HUD navigation scheme {:?}, allowed {local}",
                            uri.split(':').next()
                        );
                        args.SetCancel(!local)?;
                    }
                    Ok(())
                })),
                &mut token,
            )?;
            webview.add_NavigationCompleted(
                &NavigationCompletedEventHandler::create(Box::new(|_, args| {
                    if let Some(args) = args {
                        let mut success = windows::core::BOOL::default();
                        args.IsSuccess(&mut success)?;
                        if !success.as_bool() {
                            let mut status = COREWEBVIEW2_WEB_ERROR_STATUS::default();
                            args.WebErrorStatus(&mut status)?;
                            bevy::log::warn!(target: "empire_client::hud::webview::native", "WebView2 HUD local page load failed: {status:?}");
                        }
                    }
                    Ok(())
                })),
                &mut token,
            )?;
            webview.add_NewWindowRequested(
                &NewWindowRequestedEventHandler::create(Box::new(|_, args| {
                    if let Some(args) = args {
                        args.SetHandled(true)?;
                    }
                    Ok(())
                })),
                &mut token,
            )?;
            match page(lobby) {
                Page::Url(url) => webview.Navigate(&HSTRING::from(url))?,
                Page::Html(html) => webview.NavigateToString(&HSTRING::from(html))?,
            }
            (device, target, webview, bounds)
        };
        let pointer = PointerHook::attach(hwnd, composition, regions.clone())?;
        Ok(Active {
            lobby,
            regions,
            pointer,
            keeper: PaintKeeper::start(hwnd),
            controller,
            webview,
            _target: target,
            _device: device,
            signals: self.signals,
            bounds,
            scale: 0.0,
            _apartment: self.apartment,
        })
    }
}

struct Controller(ICoreWebView2Controller);

impl Drop for Controller {
    fn drop(&mut self) {
        unsafe {
            let _ = self.0.Close();
        }
    }
}

pub(super) struct Active {
    /// Whether the lobby page, not the battlefield HUD, is the one loaded.
    lobby: bool,
    regions: Regions,
    pub pointer: PointerHook,
    pub keeper: PaintKeeper,
    controller: Controller,
    webview: ICoreWebView2,
    _target: IDCompositionTarget,
    _device: IDCompositionDevice,
    signals: Receiver<HudMessage>,
    bounds: RECT,
    /// The page's current rasterization scale (CSS pixel to physical pixel).
    scale: f64,
    _apartment: Apartment,
}

impl Active {
    /// Fits the page to the client area. The page lays out on a canvas about `HUD_CANVAS_HEIGHT` CSS pixels
    /// tall whatever the screen, so the HUD keeps the browser design's proportions from 720p to 4K; a
    /// monitor scaled further than that keeps its own scale.
    pub(super) fn resize(&mut self, width: i32, height: i32, monitor_scale: f64) -> Result<()> {
        if width <= 0 || height <= 0 {
            return Ok(());
        }
        let scale = scale_override().unwrap_or_else(|| monitor_scale.max(f64::from(height) / HUD_CANVAS_HEIGHT));
        let rescaled = (scale - self.scale).abs() > 0.01;
        let mounted = self.scale > 0.0;
        if rescaled {
            unsafe {
                self.controller.0.cast::<ICoreWebView2Controller3>()?.SetRasterizationScale(scale)?;
            }
            self.scale = scale;
        }
        if self.bounds.right != width || self.bounds.bottom != height {
            let bounds = RECT {
                right: width,
                bottom: height,
                ..RECT::default()
            };
            unsafe {
                self.controller.0.SetBounds(bounds)?;
            }
            self.bounds = bounds;
        }
        // Changing monitor and physical size together can leave the logical
        // viewport unchanged. No CSS resize event is guaranteed in that case.
        // A page still navigating publishes the new ratio when it mounts.
        if rescaled && mounted {
            let _ = self.push(&format!(r#"{{"type":"display_scale","ratio":{scale}}}"#));
        }
        Ok(())
    }

    pub(super) fn lobby(&self) -> bool {
        self.lobby
    }

    /// Swaps between the lobby and the battlefield HUD. The new page publishes its own hit regions;
    /// until then the mouse belongs to the battlefield.
    pub(super) fn show_lobby(&mut self, lobby: bool) -> Result<()> {
        if let Ok(mut current) = self.regions.lock() {
            current.clear();
        }
        self.lobby = lobby;
        match page(lobby) {
            Page::Url(url) => unsafe { self.webview.Navigate(&HSTRING::from(url)) },
            Page::Html(_) => Ok(()),
        }
    }

    pub(super) fn receive(&self) -> Option<HudMessage> {
        self.signals.try_recv().ok()
    }

    /// Reloads the page from its folder (development hot reload).
    pub(super) fn reload(&self) -> Result<()> {
        unsafe { self.webview.Reload() }
    }

    pub(super) fn push(&self, json: &str) -> Result<()> {
        unsafe { self.webview.PostWebMessageAsJson(&HSTRING::from(json)) }
    }

    pub(super) fn focus_editor(&self) -> Result<()> {
        self.pointer.set_editing(true);
        unsafe {
            self.controller
                .0
                .MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC)
        }
    }
}
