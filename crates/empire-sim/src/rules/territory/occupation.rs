use empire_contracts::generated::ResourceType;

use crate::engine::World;

impl World {
    /// Gathering work is measured in milli-resources; a resident delivery is
    /// already a whole batch. Their fractional credits must never be mixed.
    pub(crate) fn occupied_gather_work(
        &mut self,
        owner: i32,
        node: u32,
        kind: ResourceType,
        work: i32,
    ) -> i32 {
        self.occupied_yield(owner, node, kind, work, 0)
    }

    pub(crate) fn occupied_delivery(
        &mut self,
        owner: i32,
        workplace: u32,
        kind: ResourceType,
        batch: i32,
    ) -> i32 {
        self.occupied_yield(owner, workplace, kind, batch, 4)
    }

    fn occupied_yield(
        &mut self,
        owner: i32,
        source: u32,
        kind: ResourceType,
        amount: i32,
        offset: usize,
    ) -> i32 {
        let Some(land) = &mut self.territory else {
            return amount;
        };
        let rate = land.config.occupation.occupied_value_permille;
        if rate == 1000 || amount <= 0 {
            return amount;
        }
        let site = self.entities.get(source).expect("production source exists");
        let Some(region) = land.at_position(&self.map, site.x, site.y) else {
            return amount;
        };
        if region.controller != Some(owner) || region.owner == Some(owner) {
            return amount;
        }
        let scaled = i64::from(amount) * i64::from(rate);
        if scaled % 1000 == 0 {
            return (scaled / 1000) as i32;
        }
        let slot = offset
            + match kind {
                ResourceType::Food => 0,
                ResourceType::Wood => 1,
                ResourceType::Gold => 2,
                ResourceType::Stone => 3,
            };
        let fractions = land.yield_fractions.entry(owner).or_default();
        let scaled = scaled + i64::from(fractions[slot]);
        fractions[slot] = (scaled % 1000) as u16;
        if *fractions == [0; 8] {
            land.yield_fractions.remove(&owner);
        }
        (scaled / 1000) as i32
    }
}
