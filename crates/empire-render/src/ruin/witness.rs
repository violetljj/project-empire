//! Exercise the same Bevy collector used in a match. Start from a real
//! host seat and its resolved content, then edit only copies of the public
//! projection to control the precise relationship of the two snapshots.
use super::*;
use crate::regiments::BattleReports;
use empire_host::runner::{BuildingLoss, EntityView};
use empire_host::view::ViewSample;
use std::{sync::Arc, time::Duration};

fn show(app: &mut App, previous: &WorldView, current: &WorldView, reload: bool) {
    {
        let mut reports = app.world_mut().resource_mut::<BattleReports>();
        reports.reloaded = reload;
        reports.sample = Some(ViewSample {
            previous: Arc::new(previous.clone()),
            current: Arc::new(current.clone()),
            alpha: 1.,
        });
    }
    app.update();
}

#[test]
fn a_visible_ram_needs_damage_and_a_reset_and_cannot_echo_after_fog_or_load() {
    let (host, field) = empire_host::scenarios::spawn(
        "regiment_clash",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let mut old = host.sample_view().current.as_ref().clone();
    drop(host);
    old.tick = 9;
    let site = Footing {
        id: u32::MAX,
        center: Vec3::new(16., 0., 18.),
        ..tests::cottage()
    };
    let seat = Arc::make_mut(old.player_view.as_mut().unwrap());
    seat.own_entities.truncate(1);
    let ram = &mut seat.own_entities[0];
    ram.def_id = "battering_ram".into();
    ram.target_entity_id = Some(site.id);
    ram.attack_cooldown_ticks = 1;
    ram.x = 17_540;
    ram.y = 18_000;
    old.entities = vec![
        EntityView {
            id: ram.id,
            owner_id: ram.owner_id,
            x: ram.x,
            y: ram.y,
            radius_milli: 480,
            ..default()
        },
        EntityView {
            id: site.id,
            owner_id: 1,
            x: 16_000,
            y: 18_000,
            hp_permille: 1000,
            ..default()
        },
    ];
    let mut hit = old.clone();
    hit.tick += 1;
    hit.entities[1].hp_permille = 710;
    assert!(strike::observe(site, &old, &hit, false).is_none());
    Arc::make_mut(hit.player_view.as_mut().unwrap()).own_entities[0].attack_cooldown_ticks = 85;
    let mut obscured = hit.clone();
    let seat = Arc::make_mut(obscured.player_view.as_mut().unwrap());
    let mut fog = seat.fog.to_vec();
    fog[(18 * seat.map_width + 17) as usize] = 1;
    seat.fog = fog.into();
    // The centre is lit, but the actual frontage is not.
    assert!(strike::observe(site, &old, &obscured, false).is_none());
    let mut invalid = hit.clone();
    invalid.tick += 1;
    assert!(strike::observe(site, &old, &invalid, false).is_none());
    invalid.tick = hit.tick;
    invalid.entities[1].hp_permille = 1000;
    assert!(strike::observe(site, &old, &invalid, false).is_none());
    invalid.entities.pop();
    assert!(strike::observe(site, &old, &invalid, true).is_none());
    invalid.building_losses = Arc::new(vec![BuildingLoss {
        id: site.id,
        tick: old.tick,
    }]);
    assert!(strike::observe(site, &old, &invalid, true).is_some());
    invalid.observing = true;
    assert!(strike::observe(site, &old, &invalid, true).is_none());

    let mut app = App::new();
    app.insert_resource(BattlefieldMap::from(field))
        .init_resource::<Time>()
        .init_resource::<Playback>()
        .init_resource::<Effects>()
        .init_resource::<BattleReports>()
        .add_systems(Update, gather);
    let root = app
        .world_mut()
        .spawn((
            ActorMark {
                id: site.id,
                building: true,
                unit: false,
                issued: false,
                radius: 1.,
                height: site.height,
                hp: 1000,
                hurt_at: 0.,
            },
            BuildingModel {
                model: Entity::PLACEHOLDER,
                half: 1.,
                height: Some(site.height),
            },
            Plot::new("house", 1, site.id, 1.),
            Transform::from_translation(site.center),
        ))
        .id();
    show(&mut app, &old, &old, false);
    app.world_mut().get_mut::<ActorMark>(root).unwrap().hp = 710;
    show(&mut app, &old, &hit, false);
    let source = |app: &App| app.world().resource::<Effects>().damaged[&root];
    let hit_side = source(&app).strike.unwrap().outward;
    assert!(hit_side.dot(Vec2::X) > 0.999);
    let scar = source(&app).site.scar.unwrap();
    assert!(scar.x > 0.9 && scar.y.abs() < 0.001);

    let elapsed = Duration::from_millis(136);
    app.world_mut().resource_mut::<Time>().advance_by(elapsed);
    app.update();
    let age = source(&app).hit;
    assert!((age - elapsed.as_secs_f32()).abs() < 0.001);
    app.world_mut().resource_mut::<Playback>().switch(elapsed);
    app.world_mut()
        .resource_mut::<Time>()
        .advance_by(Duration::from_secs(3));
    app.update();
    assert_eq!(source(&app).hit, age);

    let mut hidden = hit.clone();
    hidden.tick += 1;
    let seat = Arc::make_mut(hidden.player_view.as_mut().unwrap());
    let mut fog = seat.fog.to_vec();
    fog[(18 * seat.map_width + 16) as usize] = 1;
    seat.fog = fog.into();
    show(&mut app, &hit, &hidden, false);
    assert!(app.world().resource::<Effects>().sources.is_empty());
    let mut returned = hit.clone();
    returned.tick = hidden.tick + 1;
    show(&mut app, &hidden, &returned, false);
    assert!(source(&app).strike.is_none() && source(&app).hit.is_infinite());
    assert_eq!(source(&app).site.scar, Some(scar));

    // Even a coincident app timestamp must not recreate the prior blow.
    let now = app.world().resource::<Time>().elapsed_secs();
    app.world_mut().get_mut::<ActorMark>(root).unwrap().hurt_at = now;
    show(&mut app, &old, &hit, true);
    assert!(source(&app).strike.is_none() && source(&app).site.scar.is_none());
    assert!(app.world().resource::<Effects>().sources.is_empty());
}
