use empire_contracts::generated::SimEvent;
use empire_sim::engine::World;

use crate::last_seen;

pub(super) fn visible(world: &World, viewer: i32, event: &SimEvent) -> bool {
    let own = |id: i32| id == viewer;
    let visible_at =
        |x: i32, y: i32| world.is_visible(viewer, x.div_euclid(1000), y.div_euclid(1000));
    let visible_actor = |id: u32| {
        world
            .entities
            .get(id)
            .is_some_and(|actor| last_seen::live_actor(world, viewer, actor))
    };
    match event {
        // These are match-wide state changes, not reports of an unseen action.
        SimEvent::GameOver { .. }
        | SimEvent::SeasonChanged { .. }
        | SimEvent::TreatyEnded { .. }
        | SimEvent::PlayerDefeated { .. }
        | SimEvent::VictoryCountdownStarted { .. } => true,
        SimEvent::MercenariesHired { player_id, .. }
        | SimEvent::EstateBonusApplied { player_id, .. }
        | SimEvent::EstateTithePaid { player_id, .. }
        | SimEvent::HerdBorn { player_id, .. }
        | SimEvent::HerdSlaughtered { player_id, .. }
        | SimEvent::PlunderAwarded { player_id, .. }
        | SimEvent::BuildingPacked { player_id, .. }
        | SimEvent::BuildingUnpacked { player_id, .. }
        | SimEvent::AgeBranchSelected { player_id, .. }
        | SimEvent::AgeAdvanced { player_id, .. }
        | SimEvent::UnderAttack { player_id, .. }
        | SimEvent::CommandRejected { player_id, .. }
        | SimEvent::CivBonusTriggered { player_id, .. }
        | SimEvent::EdictEnacted { player_id, .. } => own(*player_id),
        SimEvent::HerdDrivenOff {
            player_id,
            former_owner_id,
            ..
        } => own(*player_id) || own(*former_owner_id),
        SimEvent::EntitySpawned {
            owner_id,
            entity_id,
            x,
            y,
            ..
        }
        | SimEvent::EntityDied {
            owner_id,
            entity_id,
            x,
            y,
            ..
        } => {
            own(*owner_id)
                || (visible_at(*x, *y)
                    && world.entities.get(*entity_id).is_none_or(|actor| {
                        !actor.stealthed
                            || empire_sim::combat::is_entity_visible(world, viewer, actor)
                    }))
        }
        SimEvent::SacredSiteCaptured { owner_id, x, y, .. } => own(*owner_id) || visible_at(*x, *y),
        SimEvent::ResourceDepleted { tile_x, tile_y, .. } => {
            world.is_visible(viewer, *tile_x, *tile_y)
        }
        SimEvent::BuildingCompleted {
            entity_id,
            owner_id,
            ..
        }
        | SimEvent::TurretUpgraded {
            entity_id,
            owner_id,
            ..
        } => own(*owner_id) || visible_actor(*entity_id),
        SimEvent::TacticalCallout { x, y, .. } => visible_at(*x, *y),
        SimEvent::AbilityActivated {
            player_id,
            entity_id,
            x,
            y,
            ..
        } => own(*player_id) || (visible_at(*x, *y) && visible_actor(*entity_id)),
        SimEvent::UnitConverted {
            old_owner_id,
            new_owner_id,
            entity_id,
            x,
            y,
            ..
        } => {
            own(*old_owner_id)
                || own(*new_owner_id)
                || (visible_at(*x, *y) && visible_actor(*entity_id))
        }
        SimEvent::ChargeBlocked {
            at,
            regiment_id,
            by_regiment_id,
            ..
        } => {
            visible_at(at.x, at.y)
                && world.regiments.as_ref().is_some_and(|army| {
                    [regiment_id, by_regiment_id].into_iter().all(|id| {
                        world.entities.iter().any(|actor| {
                            army.regiment_id(actor.id) == Some(*id)
                                && world.render_visible(viewer, actor)
                        })
                    })
                })
        }
        SimEvent::MapFlare { player_id, .. } => {
            own(*player_id) || world.mutually_allied(viewer, *player_id)
        }
        SimEvent::TermsOffered { offer, .. } => {
            own(offer.to_player_id) || own(offer.from_player_id)
        }
        SimEvent::TermsResolved {
            subject_id,
            other_id,
            ..
        } => own(*subject_id) || own(*other_id),
        SimEvent::TributeSent {
            from_player_id,
            to_player_id,
            ..
        } => own(*from_player_id) || own(*to_player_id),
        SimEvent::VassalRebelled {
            vassal_id,
            overlord_id,
            ..
        } => own(*vassal_id) || own(*overlord_id),
        SimEvent::DiplomacyChanged {
            player_id,
            target_player_id,
            ..
        } => own(*player_id) || own(*target_player_id),
    }
}
