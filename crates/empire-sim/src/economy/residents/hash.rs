use super::Residents;
use crate::math::StateHasher;

impl Residents {
    pub fn write_hash(&self, h: &mut StateHasher) {
        for (&owner, boroughs) in &self.quarters {
            boroughs.write_hash(owner, h);
        }
        h.write_string("desktop_v1/residents");
        h.write_int(self.next_draft);
        if let Some(revision) = self.topology {
            h.write_int(1);
            h.write_int(revision as i32);
            h.write_int((revision >> 32) as i32);
        } else {
            h.write_int(0);
        }
        h.write_int(self.people.len() as i32);
        for (&id, p) in &self.people {
            h.write_int(id as i32);
            h.write_int(p.owner);
            h.write_int(p.home.unwrap_or(0) as i32);
            h.write_int(p.job.unwrap_or(0) as i32);
            h.write_int(p.state as i32);
            h.write_int(p.draft.map_or(0, |(group, _)| group));
            h.write_int(p.draft.map_or(-1, |(_, role)| role as i32));
            h.write_int(i32::from(p.blocked));
            h.write_int(i32::from(p.working_elsewhere));
            p.delivery.write_hash(h);
            p.stroll.write_hash(h);
            if let Some(site) = p.auto_foundation {
                h.write_string("auto_foundation");
                h.write_int(site as i32);
            }
        }
        h.write_int(self.homes.len() as i32);
        for (&id, home) in &self.homes {
            h.write_int(id as i32);
            h.write_int(home.owner);
            h.write_int(home.tier as i32);
            h.write_int(home.birth_ticks as i32);
            h.write_int(home.upgrade_ticks as i32);
            h.write_int(home.tax_ticks as i32);
            h.write_int(home.last_update as i32);
            if let Some(r) = &home.receipt {
                h.write_string("market_receipt");
                h.write_int(r.building_id as i32);
                h.write_int(r.tick as i32);
                h.write_int(r.advanced_ticks);
                h.write_int(r.benefit as i32);
            }
            h.write_int(home.needs.len() as i32);
            for &need in &home.needs {
                h.write_int(need as i32);
            }
        }
        h.write_int(self.jobs.len() as i32);
        for (&id, job) in &self.jobs {
            h.write_int(id as i32);
            h.write_int(job.owner);
            h.write_int(job.slots);
            h.write_int(job.priority as i32);
            h.write_int(job.assigned);
            h.write_int(job.output as i32);
            h.write_int(job.stop_reason.map_or(-1, |reason| reason as i32));
        }
        if !self.birth_pacing.is_empty() {
            h.write_string("birth_pacing");
            h.write_int(self.birth_pacing.len() as i32);
            for (&owner, pacing) in &self.birth_pacing {
                h.write_int(owner);
                pacing.write_hash(h);
            }
        }
        if !self.lost_timber.is_empty() {
            h.write_string("lost_timber");
            h.write_int(self.lost_timber.len() as i32);
            for &owner in &self.lost_timber {
                h.write_int(owner);
            }
        }
        if !self.crew_watches.is_empty() {
            h.write_string("foundation_crew");
            h.write_int(self.crew_watches.len() as i32);
            for (&site, watch) in &self.crew_watches {
                h.write_int(site as i32);
                watch.write_hash(h);
            }
        }
    }
}
