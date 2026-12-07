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
    } else {
        config.matches
    };
    let mut jobs = Vec::new();
    jobs.try_reserve_exact(count)
        .map_err(|e| format!("cannot allocate {count} fixtures: {e}"))?;
    let mut add = |pair: usize, a: &str, b: &str| -> Result<(), String> {
        let seed = i64::try_from(pair)
            .ok()
            .and_then(|n| n.checked_mul(97))
            .and_then(|n| n.checked_add(i64::from(config.seed)))
            .and_then(|n| i32::try_from(n).ok())
            .ok_or("fixture seed exceeds the 32-bit map seed range")?;
        jobs.push(Job {
            index: jobs.len(),
            desktop: config.desktop,
            endgame: config.endgame,
            seed,
            civ_a: a.into(),
            civ_b: b.into(),
            map: config.map.clone(),
            difficulty: config.difficulty.clone(),
            max_ticks: config.max_ticks,
            size: config.size,
        });
        Ok(())
    };
    if config.round_robin {
        // Keep the first seat fixed, rotating the rest. All legs in one round
        // share their map seed; the reverse leg changes only the physical seats.
        let mut circle: Vec<Option<&str>> = civs.iter().map(|s| Some(s.as_str())).collect();
        if circle.len() % 2 == 1 {
            circle.push(None);
        }
        let rounds = circle.len() - 1;
        for cycle in 0..config.matches {
            for round in 0..rounds {
                for i in 0..circle.len() / 2 {
                    if let (Some(a), Some(b)) = (circle[i], circle[rounds - i]) {
                        add(cycle * rounds + round, a, b)?;
                        add(cycle * rounds + round, b, a)?;
                    }
                }
                circle[1..].rotate_right(1);
            }
        }
    } else if let Some(pinned) = config.civ_a.as_ref().or(config.civ_b.as_ref()) {
        let others: Vec<_> = civs.iter().filter(|c| *c != pinned).collect();
        for i in 0..count {
            let pair = i / 2;
            let other = others[pair % others.len()];
            let a = config.civ_a.as_ref().unwrap_or(other);
            let b = config.civ_b.as_ref().unwrap_or(other);
            if i.is_multiple_of(2) {
                add(pair, a, b)?;
            } else {
                add(pair, b, a)?;
            }
        }
    } else {
        for i in 0..count {
            let seat = 2 * (i % civs.len()) % civs.len();
            add(i, &civs[seat], &civs[(seat + 1) % civs.len()])?;
        }
    }
    Ok(jobs)
}
