use super::{Job, Settings};

pub(super) fn fixtures(config: &Settings, civs: &[String]) -> Result<Vec<Job>, String> {
    if civs.len() < 2 {
        return Err("the registry requires at least two civilizations".into());
    }
    for pinned in [&config.civ_a, &config.civ_b].into_iter().flatten() {
        if !civs.contains(pinned) {
            return Err(format!(
                "unknown civilization {pinned:?}; choose {}",
                civs.join(", ")
            ));
        }
    }
    let count = if config.round_robin {
        if config.civ_a.is_some() || config.civ_b.is_some() {
            return Err("--round-robin uses the whole roster; omit --civA and --civB".into());
        }
        config
            .matches
            .checked_mul(civs.len())
            .and_then(|n| n.checked_mul(civs.len() - 1))
            .ok_or("round-robin fixture count overflows")?
    } else if config.ladder.is_some() {
        config
            .matches
            .checked_mul(civs.len())
            .ok_or("ladder fixture count overflows")?
    } else {
        config.matches
    };
    if let Some(i) = config.fixture
        && i >= count
    {
        return Err(format!(
            "--fixture {i} out of range for {count} scheduled games"
        ));
    }
    let cycle_size = count / config.matches;
    let mut index = config.fixture.map_or(0, |i| i / cycle_size * cycle_size);
    let mut jobs = Vec::new();
    jobs.try_reserve_exact(if config.fixture.is_some() { 1 } else { count })
        .map_err(|e| format!("cannot allocate {count} fixtures: {e}"))?;
    let mut add =
        |pair: usize, a: &str, b: &str, reverse_levels: bool, map: &str| -> Result<(), String> {
            let current = index;
            index += 1;
            if config.fixture.is_some_and(|wanted| wanted != current) {
                return Ok(());
            }
            let seed = i64::try_from(pair)
                .ok()
                .and_then(|n| n.checked_mul(97))
                .and_then(|n| n.checked_add(i64::from(config.seed)))
                .and_then(|n| i32::try_from(n).ok())
                .ok_or("fixture seed exceeds the 32-bit map seed range")?;
            let mut difficulties = config
                .ladder
                .clone()
                .unwrap_or_else(|| [config.difficulty.clone(), config.difficulty.clone()]);
            if reverse_levels {
                difficulties.swap(0, 1);
            }
            jobs.push(Job {
                verify: config.verify_all
                    || config.fixture.is_some()
                    || current.is_multiple_of(1000)
                    || (!config.cycle_maps.is_empty() && current.is_multiple_of(cycle_size)),
                index: current,
                desktop: config.desktop,
                endgame: config.endgame,
                seed,
                civ_a: a.into(),
                civ_b: b.into(),
                map: map.into(),
                difficulties,
                ladder: config.ladder.is_some(),
                max_ticks: config.max_ticks,
                size: config.size,
            });
            Ok(())
        };
    let selected = |n: usize, per: usize| match config.fixture {
        None => 0..n,
        Some(i) => (i / per)..(i / per + 1),
    };
    if config.ladder.is_some() {
        let cycles = selected(config.matches, civs.len());
        for seed in cycles {
            for (index, civ) in civs.iter().enumerate() {
                // In each adjacent pair of civs use the same map and alternate
                // the stronger seat. The next seed reverses the pair's map.
                let map = if !config.mixed_ladder {
                    config.map.as_str()
                } else if (seed + index / 2).is_multiple_of(2) {
                    super::BLACKWOOD
                } else {
                    super::TWIN_RIVER
                };
                add(seed, civ, civ, (seed + index).is_multiple_of(2), map)?;
            }
        }
    } else if config.round_robin {
        // Keep the first seat fixed, rotating the rest. All legs in one round
        // share their map seed; the reverse leg changes only the physical seats.
        let mut circle: Vec<Option<&str>> = civs.iter().map(|s| Some(s.as_str())).collect();
        if circle.len() % 2 == 1 {
            circle.push(None);
        }
        let rounds = circle.len() - 1;
        for cycle in selected(config.matches, civs.len() * (civs.len() - 1)) {
            let map = if config.cycle_maps.is_empty() {
                &config.map
            } else {
                &config.cycle_maps[cycle % config.cycle_maps.len()]
            };
            for round in 0..rounds {
                for i in 0..circle.len() / 2 {
                    if let (Some(a), Some(b)) = (circle[i], circle[rounds - i]) {
                        add(cycle * rounds + round, a, b, false, map)?;
                        add(cycle * rounds + round, b, a, false, map)?;
                    }
                }
                circle[1..].rotate_right(1);
            }
        }
    } else if let Some(pinned) = config.civ_a.as_ref().or(config.civ_b.as_ref()) {
        let others: Vec<_> = civs.iter().filter(|c| *c != pinned).collect();
        for i in selected(count, 1) {
            let pair = i / 2;
            let other = others[pair % others.len()];
            let a = config.civ_a.as_ref().unwrap_or(other);
            let b = config.civ_b.as_ref().unwrap_or(other);
            if i.is_multiple_of(2) {
                add(pair, a, b, false, &config.map)?;
            } else {
                add(pair, b, a, false, &config.map)?;
            }
        }
    } else {
        for i in selected(count, 1) {
            let seat = 2 * (i % civs.len()) % civs.len();
            add(
                i,
                &civs[seat],
                &civs[(seat + 1) % civs.len()],
                false,
                &config.map,
            )?;
        }
    }
    Ok(jobs)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rotating_circuits_match_separate_runs_including_each_sampled_replay() {
        use super::super::{parse, settings};
        let roster = (0..8).map(|i| format!("civ-{i}")).collect::<Vec<_>>();
        let opts = |args: &str| {
            settings(
                &parse(args.split_whitespace().map(String::from)).unwrap(),
                None,
            )
        };
        let batch = opts(
            "--desktop --round-robin --cycle-maps blackwood_pass,twin_river_crossings --matches 6",
        )
        .unwrap();
        let jobs = fixtures(&batch, &roster).unwrap();
        assert_eq!(jobs.len(), 336);
        for (i, chunk) in jobs.as_chunks::<56>().0.iter().enumerate() {
            let map = if i % 2 == 0 {
                "blackwood_pass"
            } else {
                "twin_river_crossings"
            };
            let single = opts(&format!(
                "--desktop --round-robin --map {map} --seed {}",
                1000 + 679 * i
            ))
            .unwrap();
            for (job, one) in chunk.iter().zip(fixtures(&single, &roster).unwrap()) {
                assert_eq!(job.index, one.index + i * 56);
                assert_eq!(
                    (&job.civ_a, &job.civ_b, job.seed, &job.map, job.verify),
                    (&one.civ_a, &one.civ_b, one.seed, &one.map, one.verify)
                );
            }
        }
        let every = opts("--desktop --matches 6 --verify-all").unwrap();
        assert!(fixtures(&every, &roster).unwrap().iter().all(|j| j.verify));
        for args in [
            "--round-robin --cycle-maps a,b",
            "--desktop --cycle-maps a,b",
            "--desktop --round-robin --cycle-maps a,",
            "--desktop --round-robin --cycle-maps a,b --map a",
        ] {
            assert!(opts(args).is_err(), "{args}");
        }
    }

    #[test]
    fn selection_preserves_the_original_fixture_identity_even_in_later_cycles() {
        let civs: Vec<_> = (0..5).map(|i| format!("civ-{i}")).collect();
        for args in [
            "",
            "--round-robin",
            "--desktop --round-robin --cycle-maps a,b",
            "--desktop --mixed-ladder --ladder casual,standard",
            "--civB civ-2",
        ] {
            let flags = super::super::parse(
                format!("--matches 3 {args}")
                    .split_whitespace()
                    .map(str::to_owned),
            )
            .unwrap();
            let mut s = super::super::settings(&flags, None).unwrap();
            let schedule = fixtures(&s, &civs).unwrap();
            for j in &schedule {
                s.fixture = Some(j.index);
                let chosen = fixtures(&s, &civs).unwrap();
                assert_eq!(chosen.len(), 1);
                let job = &chosen[0];
                assert_eq!(
                    (
                        job.index,
                        job.seed,
                        &job.map,
                        &job.civ_a,
                        &job.civ_b,
                        &job.difficulties
                    ),
                    (j.index, j.seed, &j.map, &j.civ_a, &j.civ_b, &j.difficulties)
                );
            }
            s.fixture = Some(schedule.len());
            assert!(fixtures(&s, &civs).is_err());
        }
    }

    #[test]
    fn ladder_holds_civ_and_seed_constant_and_balances_the_stronger_seat() {
        let flags = super::super::parse(
            [
                "--ladder",
                "hard,grandmaster",
                "--desktop",
                "--mixed-ladder",
            ]
            .map(str::to_owned)
            .into_iter(),
        )
        .unwrap();
        let settings = super::super::settings(&flags, None).unwrap();
        let civs: Vec<_> = (0..8).map(|i| format!("civ-{i}")).collect();
        let jobs = fixtures(&settings, &civs).unwrap();
        assert_eq!(jobs.len(), 24);
        for (cycle, group) in jobs.as_chunks::<8>().0.iter().enumerate() {
            assert_eq!(
                group
                    .iter()
                    .filter(|j| j.difficulties[0] == "grandmaster")
                    .count(),
                4
            );
            for map in [super::super::BLACKWOOD, super::super::TWIN_RIVER] {
                assert_eq!(group.iter().filter(|j| j.map == map).count(), 4);
                assert_eq!(
                    group
                        .iter()
                        .filter(|j| j.map == map && j.difficulties[0] == "grandmaster")
                        .count(),
                    2
                );
            }
            for (index, job) in group.iter().enumerate() {
                assert_eq!((&job.civ_a, &job.civ_b), (&civs[index], &civs[index]));
                assert_eq!(job.seed, 1000 + 97 * cycle as i32);
                assert_eq!(job.difficulties[(cycle + index) % 2], "grandmaster");
            }
        }
    }
}
