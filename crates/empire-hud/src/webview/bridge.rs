use empire_contracts::generated::{DesktopHudActionRequest, SimCommand};
use empire_host::hud::{self, HudAction, HudContext};
use serde_json::Value;
use std::ops::Deref;

use empire_client_core::{GraphicsQuality, HostRuntime};
use empire_host::runner::WorldView;
use empire_input::{BattlefieldContext, BattlefieldInput};

use super::pointer::Rect;
pub(super) use empire_host::hud::CancelGate;

pub(super) enum HudMessage {
    /// The prototype page (`hud.html`): one panel plus its rally button and note field.
    Region {
        panel: Rect,
        rally: Rect,
        note: Rect,
    },
    /// Every interactive region of the page, in physical client pixels.
    Regions { rects: Vec<Rect>, dismiss: bool },
    Editing(bool),
    /// A sheet opened over the battlefield, or the last one closed.
    Modal(bool),
    /// Sound levels or window mode changed on the settings page (the fields that changed).
    Settings(Value),
    Diagnostics,
    Edited(u32),
    Command(SimCommand),
    /// Coordination traffic only, not a simulation command or an open chat channel.
    TeamSignal(empire_host::network::TeamSignal),
    EndCoRule,
    NetworkPaint(u64),
    Review(empire_host::runtime::ReviewAction),
    /// A command-plate button the player clicked.
    Action(DesktopHudActionRequest),
    /// Pick one row from the current selection, not an arbitrary list of units.
    Narrow(u32),
    /// A local crisis id only. Actors and coordinates come from the input frame.
    PickCrisis(i32),
    /// The stress page's report of what reached it (`stress.rs`).
    Probe(Value),
    Cue(String),
    /// A minimap click or drag: centre the battlefield on this tile position.
    Jump(f32, f32, bool),
    Order(f32, f32, Option<bool>),
    Menu(hud::MenuAction),
    /// The player picked a graphics setting in the menu.
    Graphics(GraphicsQuality),
    /// A freshly loaded page is listening: the map and state go to it from scratch.
    Ready,
    /// Current battlefield page requests a fresh baseline for status patches.
    StateStream,
    /// The first battlefield snapshot has populated the controls.
    FieldReady,
    /// A read-only reference for the current seat. The page never supplies a player id.
    ResearchIndex,
    /// The WebView's render process failed (sent by `native.rs`, never by a page).
    Crashed,
    /// The lobby page's answer (`lobby.js`), passed to the host as it came: skirmish, lan or cancel.
    Lobby(Value),
}

impl HudMessage {
    pub(super) fn decode(message: &str) -> Option<Self> {
        let mut data: Value = serde_json::from_str(message).ok()?;
        // Lobby messages have an action but no type. Keep the inner LAN request intact.
        if data.get("type").is_none() {
            return matches!(data["action"].as_str()?, "skirmish" | "challenge" | "lan" | "cancel").then_some(Self::Lobby(data));
        }
        match data.get("type")?.as_str()? {
            "research_index" => Some(Self::ResearchIndex),
            "region" => Some(Self::Region {
                panel: serde_json::from_value(data["rect"].take()).ok()?,
                rally: serde_json::from_value(data["rally"].take()).ok()?,
                note: serde_json::from_value(data["note"].take()).ok()?,
            }),
            "regions" => Some(Self::Regions {
                rects: serde_json::from_value(data["rects"].take()).ok()?,
                dismiss: data["dismiss"].as_bool().unwrap_or(false),
            }),
            "probe" => Some(Self::Probe(data)),
            "cue" => {
                let name = data["name"].as_str()?;
                name.strip_prefix("ui.").filter(|suffix| !suffix.is_empty())?;
                Some(Self::Cue(name.to_owned()))
            }
            "ready" => Some(Self::Ready),
            "state_stream" => Some(Self::StateStream),
            "field_ready" => Some(Self::FieldReady),
            "narrow" => Some(Self::Narrow(u32::try_from(data["entityId"].as_u64()?).ok()?)),
            "pick_crisis" => Some(Self::PickCrisis(i32::try_from(data["regimentId"].as_u64()?).ok()?)),
            "jump" => {
                let x = data["x"].as_f64()? as f32;
                let y = data["y"].as_f64()? as f32;
                let pan = data["pan"].as_bool().unwrap_or(false);
                (x.is_finite() && y.is_finite()).then_some(Self::Jump(x, y, pan))
            }
            "order" => {
                let x = data["x"].as_f64()? as f32;
                let y = data["y"].as_f64()? as f32;
                (x.is_finite() && y.is_finite()).then_some(Self::Order(x, y, data["queue"].as_bool()))
            }
            "menu" => Some(Self::Menu(match data["action"].as_str()? {
                "open" => hud::MenuAction::Open,
                "resume" => hud::MenuAction::Resume,
                "quit" => hud::MenuAction::Quit,
                "surrender" => hud::MenuAction::Surrender,
                _ => return None,
            })),
            "graphics" => GraphicsQuality::parse(data["quality"].as_str()?).map(Self::Graphics),
            "action" => hud::decode_action(message).map(Self::Action),
            "editing" => Some(Self::Editing(data["active"].as_bool()?)),
            "modal" => Some(Self::Modal(data["open"].as_bool()?)),
            "settings" => Some(Self::Settings(data)),
            "diagnostics" => Some(Self::Diagnostics),
            "edited" => Some(Self::Edited(u32::try_from(data["length"].as_u64()?).ok()?)),
            "team_signal" => Some(Self::TeamSignal(serde_json::from_value(data["signal"].take()).ok()?)),
            "end_co_rule" if data["confirmed"] == true => Some(Self::EndCoRule),
            "network_paint" => Some(Self::NetworkPaint(data["confirmed"].as_u64()?)),
            "review" => Some(Self::Review(serde_json::from_value(data).ok()?)),
            "command" => Some(Self::Command(
                serde_json::from_value(data["command"].take()).ok()?,
            )),
            _ => None,
        }
    }

    /// The hit regions this message sets, if it sets any.
    pub(super) fn regions(&self) -> Option<Vec<Rect>> {
        match self {
            Self::Region { panel, .. } => Some(vec![*panel]),
            Self::Regions { rects, .. } => Some(rects.clone()),
            _ => None,
        }
    }
}

#[cfg(test)]
#[test]
fn page_cues_are_limited_to_named_ui_events() {
    assert!(matches!(HudMessage::decode(r#"{"type":"cue","name":"ui.click"}"#), Some(HudMessage::Cue(name)) if name == "ui.click"));
    for name in ["order.attack", "select.foot", "ui.", "ui", ""] {
        assert!(HudMessage::decode(&format!(r#"{{"type":"cue","name":"{name}"}}"#)).is_none());
    }
    assert!(HudMessage::decode(r#"{"type":"cue","name":12}"#).is_none());
}

#[cfg(test)]
#[test]
fn menu_and_minimap_messages_use_the_local_wire_shape() {
    assert!(matches!(HudMessage::decode(r#"{"type":"regions","rects":[],"dismiss":true}"#), Some(HudMessage::Regions { dismiss: true, .. })));
    assert!(matches!(HudMessage::decode(r#"{"type":"regions","rects":[]}"#), Some(HudMessage::Regions { dismiss: false, .. })));
    assert!(matches!(HudMessage::decode(r#"{"type":"narrow","entityId":9}"#), Some(HudMessage::Narrow(9))));
    assert!(matches!(HudMessage::decode(r#"{"type":"pick_crisis","regimentId":7}"#), Some(HudMessage::PickCrisis(7))));
    for id in ["-1", "4.2", "4294967296", "null", "[]"] {
        assert!(HudMessage::decode(&format!(r#"{{"type":"narrow","entityId":{id}}}"#)).is_none());
        assert!(HudMessage::decode(&format!(r#"{{"type":"pick_crisis","regimentId":{id}}}"#)).is_none());
    }
    assert!(HudMessage::decode(r#"{"type":"jump","x":1e100,"y":4}"#).is_none());
    assert!(matches!(HudMessage::decode(r#"{"type":"jump","x":8,"y":4}"#), Some(HudMessage::Jump(8.,4.,false))));
    assert!(matches!(HudMessage::decode(r#"{"type":"jump","x":8,"y":4,"pan":true}"#), Some(HudMessage::Jump(8.,4.,true))));
    assert!(matches!(HudMessage::decode(r#"{"type":"menu","action":"resume"}"#), Some(HudMessage::Menu(hud::MenuAction::Resume))));
    assert!(matches!(HudMessage::decode(r#"{"type":"order","x":16.5,"y":4}"#), Some(HudMessage::Order(16.5, 4.0, None))));
    assert!(matches!(HudMessage::decode(r#"{"type":"order","x":16.5,"y":4,"queue":true}"#), Some(HudMessage::Order(16.5, 4.0, Some(true)))));
    assert!(HudMessage::decode(r#"{"type":"menu","action":"unknown"}"#).is_none());
    assert!(matches!(HudMessage::decode(r#"{"type":"team_signal","signal":{"kind":"flag","x":4,"y":9}}"#), Some(HudMessage::TeamSignal(_))));
    assert!(HudMessage::decode(r#"{"type":"team_signal","signal":{"kind":"flag","x":4,"y":-1}}"#).is_none());
    assert!(HudMessage::decode(r#"{"type":"team_signal","signal":{"kind":"free","text":"test"}}"#).is_none());
    assert!(HudMessage::decode(r#"{"type":"end_co_rule"}"#).is_none());
    assert!(matches!(HudMessage::decode(r#"{"type":"end_co_rule","confirmed":true}"#), Some(HudMessage::EndCoRule)));
    assert!(matches!(HudMessage::decode(r#"{"type":"graphics","quality":"low"}"#), Some(HudMessage::Graphics(GraphicsQuality::Low))));
    assert!(HudMessage::decode(r#"{"type":"graphics","quality":"ultra"}"#).is_none());
    assert!(HudMessage::decode(r#"{"type":"order","x":1e100,"y":4}"#).is_none());
    let join = r#"{"action":"lan","request":{"action":"join","seat":1}}"#;
    assert!(
        matches!(HudMessage::decode(join), Some(HudMessage::Lobby(data)) if data["request"]["seat"] == 1)
    );
    assert!(HudMessage::decode(r#"{"action":"resume"}"#).is_none());
}

pub(super) struct HudState(hud::HudState);

impl Deref for HudState {
    type Target = hud::HudState;

    fn deref(&self) -> &Self::Target {
        &self.0
    }
}

impl HudState {
    pub(super) fn current(host: &HostRuntime) -> Option<Self> {
        Self::current_for_frame(&host.sample_view().current, &[], None, None)
    }

    pub(super) fn current_for_frame(
        frame: &WorldView,
        selected_ids: &[u32],
        hovered_id: Option<u32>,
        context: Option<&BattlefieldContext>,
    ) -> Option<Self> {
        let context = context.map(|context| HudContext {
            local_player_id: context.local_player_id,
            read_only: context.read_only,
        });
        hud::HudState::for_frame_with_hover(frame, selected_ids, hovered_id, context).map(Self)
    }

    pub(super) fn apply(
        &self,
        request: &DesktopHudActionRequest,
        host: &HostRuntime,
        input: Option<&mut BattlefieldInput>,
        cancellations: &mut CancelGate,
    ) -> bool {
        if let Some(applied) = hud::apply_match_action(request, host) {
            return applied;
        }
        match self.resolve(request, cancellations) {
            Some(HudAction::Command(command)) => match input {
                Some(input) => input.submit_from_hud(host, std::slice::from_ref(command)),
                None => host.submit(command.clone()).is_ok(),
            },
            Some(HudAction::Commands(commands)) => match input {
                Some(input) => input.submit_from_hud(host, commands),
                None => commands.iter().all(|command| host.submit(command.clone()).is_ok()),
            },
            Some(HudAction::Build(id)) => input.is_some_and(|input| {
                input.start_building(id.clone());
                true
            }),
            Some(HudAction::Landmark(id, order)) => input.is_some_and(|input| {
                input.start_landmark(id.clone(), order.clone());
                true
            }),
            Some(HudAction::UnpackCamp {
                entity_id,
                building_def_id,
            }) => input.is_some_and(|input| {
                input.start_unpacking(*entity_id, building_def_id.clone());
                true
            }),
            Some(HudAction::Target(mode)) => input.is_some_and(|input| {
                input.start_targeting(*mode);
                true
            }),
            None => false,
        }
    }
}
