//! A remembered grievance is not intelligence. Only the seat's last visible
//! occupied flag is retained. It can prioritize a rival, never supply target
//! coordinates, change a price or override a live dispute or a treaty.
use super::{Deserialize, PlayerView, SIM_TPS, Serialize, Strategy, hostile, rival_seat};

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(super) struct Occupation {
    occupier: i32,
    region: String,
    seen: u32,
}

impl Strategy {
    pub(super) fn recent_occupier(&self, view: &PlayerView) -> Option<i32> {
        let note = self.grievance.as_ref()?;
        (view.treaty_remaining_ticks <= 0
            && view.tick.saturating_sub(note.seen) < 3 * 60 * SIM_TPS
            && view.other_players.iter().any(|seat| {
                seat.player_id == note.occupier && hostile(seat) && rival_seat(view, seat)
            }))
        .then_some(note.occupier)
    }

    pub(super) fn remember_occupation(&mut self, view: &PlayerView) {
        if self.recent_occupier(view).is_none() {
            self.grievance = None;
        }
        if view.treaty_remaining_ticks > 0 || view.other_players.len() < 2 {
            return;
        }
        let occupied = view
            .regions
            .iter()
            .flatten()
            .filter_map(|r| {
                let id = r.controller_player_id?;
                (r.owner_player_id == Some(view.player_id)
                    && id != view.player_id
                    && view.is_visible(r.capture_tile.x, r.capture_tile.y)
                    && view
                        .other_players
                        .iter()
                        .any(|p| p.player_id == id && hostile(p) && rival_seat(view, p)))
                .then_some((id, r.id.as_str()))
            })
            .min();
        if let Some((occupier, region)) = occupied {
            match &mut self.grievance {
                Some(note) if note.occupier == occupier && note.region == region => {
                    note.seen = view.tick
                }
                slot => {
                    *slot = Some(Occupation {
                        occupier,
                        region: region.to_owned(),
                        seen: view.tick,
                    })
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::{
        Profiles,
        objective_tests::{district_scene, enemy},
    };
    use super::super::Route;
    use super::*;

    #[test]
    fn a_witnessed_seizure_breaks_a_tie_but_not_an_alarm_or_a_truce() {
        let mut v = district_scene().world().desktop_player_view(0).unwrap();
        let policy = Profiles::default().for_civilization(&v.civ_id);
        v.treaty_remaining_ticks = 0;
        v.other_players = vec![enemy(1, None), enemy(2, None)];
        let mut plan = Strategy::default();
        v.tick = 1000;
        assert_eq!(plan.council(&v, policy, true).rival, Some(1));
        let tile = {
            let home = &mut v.regions.as_mut().unwrap()[0];
            home.owner_player_id = Some(0);
            home.controller_player_id = Some(2);
            home.capture_tile.clone()
        };
        let mut remote = v.clone();
        let mut fog = v.fog.to_vec();
        fog[(tile.y * v.map_width + tile.x) as usize] = 1;
        remote.fog = fog.into();
        plan.council(&remote, policy, true);
        assert!(plan.recent_occupier(&v).is_none());
        assert_eq!(plan.council(&v, policy, true).rival, Some(2));
        assert_eq!(
            plan.grievance.as_ref().unwrap().region,
            v.regions.as_ref().unwrap()[0].id
        );
        v.regions.as_mut().unwrap()[0].controller_player_id = Some(0);
        v.tick += 60 * SIM_TPS;
        assert_eq!(plan.council(&v, policy, true).rival, Some(2));
        let mut later = v.clone();
        later.tick += 2 * 60 * SIM_TPS;
        assert_eq!(plan.clone().council(&later, policy, true).rival, Some(1));
        let mut urgent = plan.clone();
        urgent.last_interception = Some((1, Route::Economy, v.tick));
        let alarm = urgent.council(&v, policy, true);
        assert!(alarm.intercept && alarm.rival == Some(1));
        v.other_players[1].has_truce = true;
        assert_eq!(plan.council(&v, policy, true).rival, Some(1));
        v.other_players[1].has_truce = false;
        assert!(plan.recent_occupier(&v).is_none());
    }
}
