//! Private desktop lobby bridge. The network socket and its credentials never live here.
use bevy::prelude::{Resource, SystemSet};
use serde_json::{Value, json};
use std::collections::VecDeque;

/// The lobby remains on screen while the first battlefield frame is being rendered.
#[derive(Resource)]
pub struct LobbyCatalog(pub Value);

/// A single choice; native callers can still inject this as a one-shot resource.
#[derive(Resource)]
pub struct LobbyChoice(pub Value);

/// Let the host see a leave request before it considers a completed LAN launch.
#[derive(SystemSet, Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct LobbyInputReady;

/// Present only while a cross-map load is waiting for the new scene to render.
#[derive(Resource)]
pub struct ReloadCurtain;

/// WebView2 can deliver several messages during a single Bevy frame. Preserve their order in both
/// directions, and retain just the public room snapshot for the next page after a reload.
#[derive(Resource, Default)]
pub struct LobbyMailbox {
    choices: Vec<LobbyChoice>,
    outgoing: VecDeque<Value>,
    room: Option<Value>,
    /// The renderer has presented the terrain. The page may now lift its cover.
    pub terrain_ready: bool,
    /// The battlefield page has actually painted the unobscured field.
    pub battlefield_ready: bool,
}

impl LobbyMailbox {
    pub fn submit(&mut self, choice: LobbyChoice) {
        if choice.0["action"] == "lan" && choice.0["request"]["action"] == "leave" {
            self.room = None;
            self.outgoing.retain(|wire| wire["type"] != "lan");
        }
        self.choices.push(choice);
    }

    pub fn take_choices(&mut self) -> Vec<LobbyChoice> {
        std::mem::take(&mut self.choices)
    }

    pub fn reply(&mut self, reply: Value) {
        let wire = json!({ "type": "lan", "reply": reply });
        let reply = &wire["reply"];
        if reply["type"] == "room" {
            self.room = Some(wire.clone());
        } else if reply["type"] == "left" || reply["disconnected"] == true {
            self.room = None;
        }
        self.outgoing.push_back(wire);
    }

    pub fn start_error(&mut self, message: &str) {
        self.outgoing
            .push_back(json!({"type":"lobby_error", "message": message}));
    }

    pub fn page_ready(&mut self) {
        if let Some(room) = &self.room
            && !self
                .outgoing
                .iter()
                .any(|wire| wire["reply"]["type"] == "room")
        {
            self.outgoing.push_front(room.clone());
        }
    }

    pub fn flush(&mut self, mut push: impl FnMut(&str) -> bool) {
        while let Some(wire) = self.outgoing.front() {
            if !push(&wire.to_string()) {
                break;
            }
            self.outgoing.pop_front();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn same_frame_actions_and_reloads_do_not_lose_or_revive_a_room() {
        let mut mailbox = LobbyMailbox::default();
        for action in ["join", "ready"] {
            mailbox.submit(LobbyChoice(
                json!({"action":"lan","request":{"action":action}}),
            ));
        }
        let choices = mailbox.take_choices();
        assert_eq!(choices.len(), 2);
        assert_eq!(choices[0].0["request"]["action"], "join");
        assert_eq!(choices[1].0["request"]["action"], "ready");
        mailbox.reply(json!({"type":"room","status":{"yourSeat":1}}));
        mailbox.page_ready();
        assert_eq!(mailbox.outgoing.len(), 1);
        mailbox.flush(|_| false);
        assert_eq!(mailbox.outgoing.len(), 1);
        mailbox.flush(|_| true);
        mailbox.page_ready();
        assert_eq!(mailbox.outgoing[0]["reply"]["status"]["yourSeat"], 1);
        mailbox.submit(LobbyChoice(
            json!({"action":"lan","request":{"action":"leave"}}),
        ));
        mailbox.page_ready();
        assert!(mailbox.outgoing.is_empty());
    }
}
