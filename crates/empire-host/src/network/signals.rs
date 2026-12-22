//! Fixed, non-authoritative, opt-in room coordination. No invitation or free
//! text enters the HUD through this path, and it never records a SimCommand.

use std::collections::VecDeque;

use empire_contracts::generated::{ClientNetMessage, NetRoomPhase, NetRoomState};
use serde::{Deserialize, Serialize};

use super::LanStatus;

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum TeamSignal {
    Wood,
    Economy,
    Ack,
    Flag { x: u16, y: u16 },
    Convoy { x: u16, y: u16 },
}

impl TeamSignal {
    /// Snap a request to one of our own visible, selected haulers. The
    /// message contains only the tile, never a unit ID or a tracking handle.
    pub fn for_selection(self, frame: &crate::runner::WorldView, selected: &[u32]) -> Self {
        use empire_contracts::generated::EntityKind;

        let (Self::Convoy { .. }, [id], Some(player)) =
            (self, selected, frame.player_view.as_deref())
        else {
            return self;
        };
        if frame.observing || player.defeated || player.match_ended {
            return self;
        }
        let Some(unit) = player.own_entities.iter().find(|unit| {
            unit.id == *id
                && unit.owner_id == player.player_id
                && unit.hp > 0
                && unit.garrisoned_in_id.is_none()
                && player.resolved_defs.get(&unit.def_id).is_some_and(|def| {
                    def.kind == EntityKind::Unit && def.tags.iter().any(|tag| tag == "trade")
                })
        }) else {
            return self;
        };
        let (x, y) = (unit.x.div_euclid(1000), unit.y.div_euclid(1000));
        if player.is_visible(x, y)
            && let (Ok(x), Ok(y)) = (u16::try_from(x), u16::try_from(y))
        {
            return Self::Convoy { x, y };
        }
        self
    }

    pub(super) fn message(self, room: &NetRoomState) -> Option<ClientNetMessage> {
        if room.phase != NetRoomPhase::Playing {
            return None;
        }
        let marker = match self {
            Self::Wood => "wood".to_owned(),
            Self::Economy => "economy".to_owned(),
            Self::Ack => "ack".to_owned(),
            Self::Flag { x, y } | Self::Convoy { x, y } => {
                if i32::from(x.max(y)) >= room.config.map_size {
                    return None;
                }
                let verb = if matches!(self, Self::Flag { .. }) {
                    "flag"
                } else {
                    "convoy"
                };
                format!("{verb} {x} {y}")
            }
        };
        Some(ClientNetMessage::Chat {
            text: format!("@field1 {marker}"),
        })
    }

    fn parse(text: &str) -> Option<(Self, &str)> {
        let body = text.strip_prefix("@field1 ")?;
        let (action, author) = body.rsplit_once(' ')?;
        let signal = match action {
            "wood" => Self::Wood,
            "economy" => Self::Economy,
            "ack" => Self::Ack,
            _ => {
                let (verb, rest) = action.split_once(' ')?;
                let (x, y) = rest.split_once(' ')?;
                let (x, y) = (x.parse().ok()?, y.parse().ok()?);
                match verb {
                    "flag" => Self::Flag { x, y },
                    "convoy" => Self::Convoy { x, y },
                    _ => return None,
                }
            }
        };
        Some((signal, author))
    }
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub(super) struct Marker {
    seq: u64,
    tick: u32,
    pub(super) by: String,
    seat: i32,
    #[serde(flatten)]
    signal: TeamSignal,
}

#[derive(Default, Clone, Debug, PartialEq, Serialize)]
pub(super) struct TeamChannel {
    pub(super) markers: VecDeque<Marker>,
    pub(super) error: Option<&'static str>,
}

impl LanStatus {
    pub(super) fn receive_marker(&mut self, seat_index: i32, text: &str, tick: u32) {
        if !self.live.field_controls || !self.connected {
            return;
        }
        let Some((signal, author)) = TeamSignal::parse(text) else {
            return;
        };
        let seat = |index| self.room.seats.iter().find(|s| s.seat_index == index);
        let Some((own, from)) = seat(self.your_seat).zip(seat(seat_index)) else {
            return;
        };
        let valid_scope = self.your_seat == seat_index
            || (self.room.config.diplomacy_locked && own.team == from.team);
        let known_author = from.client_id.as_deref() == Some(author)
            || from.co_rulers.iter().flatten().any(|id| id == author);
        if !valid_scope || !known_author || signal.message(&self.room).is_none() {
            return;
        }
        let channel = &mut self.live.team;
        if author == self.you {
            channel.error = None;
        }
        let seq = channel.markers.back().map_or(1, |m| m.seq + 1);
        if channel.markers.len() >= 5 {
            channel.markers.pop_front();
        }
        channel.markers.push_back(Marker {
            seq,
            tick,
            by: author.to_owned(),
            seat: seat_index,
            signal,
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn private_markers_have_a_closed_vocabulary_and_require_a_known_team_author() {
        let room = serde_json::from_value(json!({
            "roomCode":"SECRET","hostClientId":"a","phase":"playing",
            "config":{"seed":1000,"mapSize":88,"diplomacyLocked":false},
            "seats":(["a","b","enemy"].into_iter().enumerate().map(|(index, id)| json!({
                "seatIndex":index,"clientId":id,"occupant":"human","name":"player",
                "civId":"aegis_kingdom","team":index / 2,"aiDifficulty":"standard",
                "connected":true,"ready":true
            })).collect::<Vec<_>>())
        }))
        .unwrap();
        let mut status = LanStatus {
            room,
            you: "a".into(),
            your_seat: 0,
            connected: true,
            issue: None,
            live: Default::default(),
        };
        status.live.field_controls = true;
        status.receive_marker(1, "@field1 wood b", 40);
        assert!(status.live.team.markers.is_empty());
        status.room.config.diplomacy_locked = true;
        status.receive_marker(1, "@field1 convoy 40 30 b", 44);
        status.receive_marker(1, "@field1 convoy 88 30 b", 45);
        status.receive_marker(1, "@field1 <html> b", 46);
        status.receive_marker(1, "@field1 wood enemy", 47);
        status.receive_marker(2, "@field1 ack enemy", 48);
        assert_eq!(status.live.team.markers.len(), 1);
        let payload = serde_json::to_value(&status.live.team).unwrap();
        assert_eq!(
            payload["markers"][0],
            json!({
                "seq":1, "seat":1, "by":"b", "kind":"convoy", "x":40, "y":30, "tick":44
            })
        );
        assert!(!payload.to_string().contains("SECRET"));
    }
}
