//! Keep the warning global. Only soften a repeated bell for the same soldier
//! the player has continuously watched take damage; never guess a nearby front.
use super::Voices;
use crate::{events::definition, spatial::Listener};
use bevy::math::Vec2;
use empire_host::runner::{EntityView, WorldView};

#[derive(Clone, Copy)]
pub(super) struct Watched {
    victim: u32,
    at: Vec2,
    rang: f64,
    watched: f64,
}

fn central(point: Option<Vec2>) -> bool {
    point.is_some_and(|p| p.abs().max_element() < 0.58)
}

fn find(view: &WorldView, id: u32) -> Option<&EntityView> {
    view.entities
        .binary_search_by_key(&id, |actor| actor.id)
        .ok()
        .map(|i| &view.entities[i])
}

fn position(actor: &EntityView) -> Vec2 {
    Vec2::new(actor.x as f32, actor.y as f32) * 0.001
}

impl Watched {
    fn follows(self, actor: &EntityView, now: f64) -> bool {
        actor.id == self.victim
            && actor.death_tick.is_none()
            && actor.hp_permille > 350
            && (0.0..=0.5).contains(&(now - self.watched))
            && (0.0..=7.5).contains(&(now - self.rang))
            && self.at.distance_squared(position(actor)) <= 0.45 * 0.45
    }

    fn from_hit(previous: &WorldView, view: &WorldView, source: u32, now: f64) -> Option<Self> {
        let seat = view.player_view.as_deref()?.player_id;
        let notice = view.notices.iter().find(|n| n.id as u32 == source)?;
        let at = notice.at.as_ref()?;
        // A notice gives a coordinate, not a victim id. Accept only a unique,
        // exact match with a local HP drop across consecutive consumed views.
        let mut hits = view.entities.iter().filter(|a| {
            a.owner_id == seat
                && (a.x, a.y) == (at.x, at.y)
                && find(previous, a.id)
                    .is_some_and(|old| old.owner_id == seat && old.hp_permille > a.hp_permille)
        });
        let actor = hits.next()?;
        if hits.next().is_some() || actor.hp_permille <= 350 || actor.death_tick.is_some() {
            return None;
        }
        let tags = &definition(view, actor.id)?.tags;
        if !tags.iter().any(|tag| tag == "military") || tags.iter().any(|tag| tag == "villager") {
            return None;
        }
        Some(Self {
            victim: actor.id,
            at: position(actor),
            rang: now,
            watched: now,
        })
    }
}

impl Voices {
    pub(crate) fn watch_alarm(&mut self, listener: Option<Listener>, view: &WorldView) {
        let Some(mut prior) = self.alarm.take() else {
            return;
        };
        if !view.paused
            && !view.observing
            && self.output_ready()
            && let Some(victim) = find(view, prior.victim)
            && prior.follows(victim, self.now)
            && central(listener.and_then(|l| l.screen(position(victim))))
        {
            prior.watched = self.now;
            self.alarm = Some(prior);
        }
    }

    // A hard pluck and a soft horn starting together sound like one alarm.
    // Leave the bell intact and fill only the unused part of the 115 ms gap.
    pub(super) fn alarm_gap(&self, event: &str) -> std::time::Duration {
        use std::time::Duration;
        if event == crate::events::warning::CALL
            && let Some(last) = self.last_bell
            && (0.0..0.115).contains(&(self.now - last))
        {
            Duration::from_secs_f64(0.115 - (self.now - last))
        } else {
            Duration::ZERO
        }
    }

    pub(crate) fn ring(
        &mut self,
        listener: Option<Listener>,
        previous: &WorldView,
        view: &WorldView,
        source: u32,
    ) {
        let next = Watched::from_hit(previous, view, source, self.now).filter(|hit| {
            !view.paused && !view.observing && central(listener.and_then(|l| l.screen(hit.at)))
        });
        let same = self
            .alarm
            .take()
            .zip(next)
            .is_some_and(|(prior, hit)| prior.victim == hit.victim);
        let sequence = self.sequence;
        self.effect("alert.under_attack", None, if same { 0.54 } else { 1. }, 0.);
        // A muted or voice-limited bell does not count as the first warning.
        if self.sequence != sequence && self.active.last().is_some_and(|v| self.gain(v) > 0.) {
            self.alarm = next;
            self.last_bell = Some(self.now);
        }
    }
}

#[test]
fn losing_focus_switching_victim_and_critical_health_all_restore_the_bell() {
    assert!(!central(None));
    assert!(!central(Some(Vec2::new(0.01, -0.7))));
    assert!(central(Some(Vec2::new(-0.19, 0.3))));
    let sample = Watched {
        victim: 14,
        at: Vec2::ZERO,
        rang: 1.,
        watched: 6.,
    };
    let mut actor = EntityView {
        id: 14,
        hp_permille: 700,
        x: 300,
        ..Default::default()
    };
    assert!(sample.follows(&actor, 6.2));
    assert!(!sample.follows(&actor, 6.6));
    assert!(
        !Watched {
            watched: 9.,
            ..sample
        }
        .follows(&actor, 9.1)
    );
    actor.id = 15;
    assert!(!sample.follows(&actor, 6.2));
    actor.id = 14;
    actor.x = 460;
    assert!(!sample.follows(&actor, 6.2));
    actor.x = 0;
    actor.hp_permille = 350;
    assert!(!sample.follows(&actor, 6.2));
}

#[test]
fn repeated_notices_require_a_witnessed_hit_on_exactly_one_local_soldier() {
    use empire_contracts::generated::{DesktopHudNotice, DesktopHudNoticeKind, Vec2i};

    let (host, _) = empire_host::scenarios::spawn(
        "regiment_clash",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let mut prior = host.sample_view().current.as_ref().clone();
    drop(host);
    let seat = prior.player_view.as_ref().unwrap().player_id;
    let mut pair = prior.entities.iter().enumerate().filter(|(_, a)| {
        a.owner_id == seat
            && definition(&prior, a.id).is_some_and(|d| d.tags.iter().any(|t| t == "military"))
    });
    let (i, target) = pair.next().unwrap();
    let id = target.id;
    let (x, y) = (target.x, target.y);
    let j = pair.next().unwrap().0;
    prior.entities[i].hp_permille = 1000;
    prior.entities[j].hp_permille = 1000;
    let mut view = prior.clone();
    view.notices.push(DesktopHudNotice {
        id: 123,
        kind: DesktopHudNoticeKind::UnderAttack,
        text: String::new(),
        at: Some(Vec2i { x, y }),
    });
    assert!(Watched::from_hit(&prior, &view, 123, 1.).is_none());
    view.entities[i].hp_permille = 900;
    assert_eq!(
        Watched::from_hit(&prior, &view, 123, 1.).unwrap().victim,
        id
    );
    assert!(Watched::from_hit(&prior, &view, 124, 1.).is_none());
    view.entities[j].x = x;
    view.entities[j].y = y;
    view.entities[j].hp_permille = 850;
    assert!(Watched::from_hit(&prior, &view, 123, 1.).is_none());
    view.entities[j].hp_permille = 1000;
    view.entities[i].x += 1;
    assert!(Watched::from_hit(&prior, &view, 123, 1.).is_none());
}
