use empire_contracts::generated::{SimCommand, Vec2i};
use serde_json::{Value, json};

use crate::host::HostRuntime;

use super::pointer::Rect;

pub(super) enum HudMessage {
    Region {
        panel: Rect,
        rally: Rect,
        note: Rect,
    },
    Editing(bool),
    Edited(u32),
    Command(SimCommand),
}

impl HudMessage {
    pub(super) fn decode(message: &str) -> Option<Self> {
        let mut data: Value = serde_json::from_str(message).ok()?;
        match data.get("type")?.as_str()? {
            "region" => Some(Self::Region {
                panel: serde_json::from_value(data["rect"].take()).ok()?,
                rally: serde_json::from_value(data["rally"].take()).ok()?,
                note: serde_json::from_value(data["note"].take()).ok()?,
            }),
            "editing" => Some(Self::Editing(data["active"].as_bool()?)),
            "edited" => Some(Self::Edited(u32::try_from(data["length"].as_u64()?).ok()?)),
            "command" => Some(Self::Command(
                serde_json::from_value(data["command"].take()).ok()?,
            )),
            _ => None,
        }
    }
}

pub(super) struct HudState {
    pub tick: u32,
    pub player_id: i32,
    pub town_center: Option<i32>,
    pub rally_applied: bool,
    rally_target: Option<Vec2i>,
    wire: Value,
}

impl HudState {
    pub(super) fn current(host: &HostRuntime) -> Option<Self> {
        let sample = host.sample_view();
        let view = sample.current.player_view.as_ref()?;
        let center = view
            .own_entities
            .iter()
            .find(|e| e.def_id == "town_center" && e.is_complete);
        let town_center = center.and_then(|e| i32::try_from(e.id).ok());
        let rally_target = center.map(|e| Vec2i {
            x: e.x,
            y: (e.y + 3_000).min(view.map_height * 1_000 - 500),
        });
        let rally_point = center.and_then(|e| e.rally_point.as_ref());
        let rally_applied = rally_point.is_some_and(|point| rally_target.as_ref() == Some(point));
        Some(Self {
            tick: view.tick,
            player_id: view.player_id,
            town_center,
            rally_applied,
            wire: json!({
                "type": "state", "tick": view.tick, "playerId": view.player_id,
                "resources": view.resources, "population": view.population,
                "populationCap": view.population_cap, "townCenter": town_center,
                "rallyTarget": rally_target, "rallyPoint": rally_point,
            }),
            rally_target,
        })
    }

    pub(super) fn wire(&self) -> String {
        self.wire.to_string()
    }

    pub(super) fn permits(&self, command: &SimCommand) -> bool {
        matches!(command, SimCommand::SetRally { player_id, building_ids, target, target_entity_id: None, .. }
            if *player_id == self.player_id && building_ids.len() == 1 && self.town_center == building_ids.first().copied()
                && self.rally_target.as_ref() == Some(target))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hud_bridge_reads_the_generated_wire_command_and_checks_its_local_seat() {
        let wire = r#"{"type":"command","command":{"type":"set_rally","playerId":2,"buildingIds":[4],"target":{"x":8500,"y":11500}}}"#;
        let Some(HudMessage::Command(command)) = HudMessage::decode(wire) else {
            panic!("decode the generated command")
        };
        let mut state = HudState {
            tick: 100,
            player_id: 2,
            town_center: Some(4),
            rally_applied: false,
            rally_target: Some(Vec2i { x: 8500, y: 11500 }),
            wire: Value::Null,
        };
        assert!(state.permits(&command));
        state.player_id = 1;
        assert!(!state.permits(&command));
    }
}
