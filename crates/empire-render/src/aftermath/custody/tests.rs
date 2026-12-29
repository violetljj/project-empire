use super::*;
use bevy::ecs::system::SystemState;
use std::time::Duration;

fn fighter(id: u32, hp: i32) -> (ActorMark, Transform) {
    (
        ActorMark {
            id,
            hp,
            issued: hp == 0,
            unit: true,
            building: false,
            height: 1.28,
            radius: 0.35,
            hurt_at: 0.,
        },
        Transform::from_xyz(6.4, 0., 7.1),
    )
}

fn scene() -> (World, Entity, DropSite) {
    let mut w = World::new();
    w.init_resource::<Time>();
    w.init_resource::<Playback>();
    let root = w.spawn(fighter(97, 0)).id();
    let mut carriers = Vec::new();
    SystemState::<Presence>::new(&mut w)
        .get_mut(&mut w)
        .unwrap()
        .carriers(&mut carriers);
    assert_eq!(carriers.len(), 1);
    let (id, carrier) = carriers[0];
    assert!(id == 97 && carrier.issued && carrier.root == root);
    assert_eq!(carrier.at, Vec2::new(6.4, 7.1));
    let site = DropSite {
        kind: Find::Colours,
        at: carrier.at,
        direction: Vec2::X,
        seed: 7,
        owner: 1,
        tick: 68,
        carrier: Some(carrier),
    };
    (w, root, site)
}

#[test]
fn armed_knight_keeps_his_one_banner_through_the_death_clip_and_entire_sink() {
    let (mut w, root, site) = scene();
    let mut state = SystemState::<Presence>::new(&mut w);
    let mut custody = Custody::start(site, 0.);
    let mut update = |world: &mut World, alpha: u8| {
        let mut look = state.get_mut(world).unwrap();
        look.begin();
        assert!(custody.advance(site, alpha, &mut look));
        let now = look.clock();
        (custody.opacity(now), site.breeze(now, false))
    };
    // Even a fast host can never use the old fixed tick delay to strip
    // the still-visible rider of his authored standard.
    assert_eq!(site.alpha(site.tick + 240), FULL);
    w.resource_mut::<Time>().advance_by(Duration::from_secs(2));
    assert_eq!(update(&mut w, 0).0, 0);
    w.entity_mut(root).remove::<ActorMark>().insert(Corpse::new(97, 2., 0.));
    w.resource_mut::<Time>().advance_by(Duration::from_secs(8));
    assert_eq!(update(&mut w, 0).0, 0);
    w.entity_mut(root).despawn();
    assert_eq!(update(&mut w, 0).0, 0);
    w.resource_mut::<Time>().advance_by(Duration::from_millis(405));
    let half = update(&mut w, 0);
    assert_eq!(half.0, FULL / 2);
    let pause = w.resource::<Time>().elapsed();
    w.resource_mut::<Playback>().switch(pause);
    w.resource_mut::<Time>().advance_by(Duration::from_secs(29));
    assert_eq!(update(&mut w, half.0), half);
    let resume = w.resource::<Time>().elapsed();
    w.resource_mut::<Playback>().switch(resume);
    w.resource_mut::<Time>().advance_by(Duration::from_millis(477));
    assert_eq!(update(&mut w, half.0).0, FULL);
    assert_eq!(site.breeze(83.1, true), 0);
}

#[test]
fn rig_loss_is_not_a_body_and_a_passer_cancels_handoff_permanently() {
    for passer in [false, true] {
        let (mut w, root, mut site) = scene();
        site.kind = Find::Shield;
        let mut state = SystemState::<Presence>::new(&mut w);
        let mut custody = Custody::start(site, 0.);
        if passer {
            w.entity_mut(root).remove::<ActorMark>().insert(Corpse::new(97, 0., 0.));
            assert!(custody.advance(site, 0, &mut state.get_mut(&mut w).unwrap()));
        }
        w.entity_mut(root).despawn();
        if passer {
            w.spawn(fighter(98, 950));
        }
        assert!(!custody.advance(site, 0, &mut state.get_mut(&mut w).unwrap()));
    }
}

#[test]
fn rising_gear_retires_instead_of_growing_back_through_a_column() {
    let (mut w, root, mut site) = scene();
    site.kind = Find::Wreck;
    w.entity_mut(root).despawn();
    let mut state = SystemState::<Presence>::new(&mut w);
    let mut custody = Custody::Opening(0.);
    w.resource_mut::<Time>().advance_by(Duration::from_millis(405));
    let rider = w.spawn(fighter(101, 820)).id();
    assert!(custody.advance(site, FULL / 2, &mut state.get_mut(&mut w).unwrap()));
    assert_eq!(custody.opacity(0.405), FULL / 2);
    w.entity_mut(rider).despawn();
    w.resource_mut::<Time>().advance_by(Duration::from_millis(115));
    assert_eq!(custody.opacity(0.52), FULL / 4);
    w.resource_mut::<Time>().advance_by(Duration::from_millis(140));
    assert!(!custody.advance(site, FULL / 4, &mut state.get_mut(&mut w).unwrap()));
}
