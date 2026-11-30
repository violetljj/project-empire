//! Try distance-equivalent reflected patches before the asymmetric annulus search. Candidate iteration and score ties determine placements and subsequent PRNG state.
use super::*;
impl Layout<'_> {
    fn try_anchor(
        &mut self,
        s: &PlayerStartSlot,
        p: Patch,
        t: i32,
        orientation: usize,
        flexible: bool,
    ) -> bool {
        for i in 0..4 {
            let dir = (orientation + i) % 4;
            let nodes = if flexible {
                self.grow(s, p, t, dir)
            } else {
                self.pattern(s, p, t, dir)
            };
            if !nodes.is_empty() && self.claim(s, p, &nodes, dir, false) {
                return true;
            }
        }
        false
    }
    pub(super) fn matching(
        &mut self,
        starts: &[PlayerStartSlot],
        p: Patch,
        rng: &mut SeededRng,
    ) -> bool {
        let turns: Vec<_> = starts.iter().map(|_| rng.next_int(0, 7)).collect();
        let phase = rng.next_int(0, 44);
        let radius = (p.inner + p.outer) / 2;
        for attempt in 0..12 {
            let angle = (phase + attempt * 17) % 45;
            let (ax, ay) = (
                radius * cos_deg_milli(angle) / 1000,
                radius * sin_deg_milli(angle) / 1000,
            );
            let mut claims = vec![];
            let mut fringe = BTreeSet::new();
            for s in starts {
                let mut options = vec![];
                let mut chosen = None;
                for trial in 0..8 {
                    let turn = (turns[s.player_index as usize] + trial) % 8;
                    let mut nodes = vec![];
                    for j in 0..p.count {
                        let (u, v) = (ax + j % 2, ay + (j >> 1) - (p.count - 1) / 4);
                        let dx = (if turn & 1 != 0 { u } else { v })
                            * if turn & 2 != 0 { -1 } else { 1 };
                        let dy = (if turn & 1 != 0 { v } else { u })
                            * if turn & 4 != 0 { -1 } else { 1 };
                        let (x, y) = (s.tile_x + dx, s.tile_y + dy);
                        let t = y * self.b.w + x;
                        if !self.free(s, p, x, y) || fringe.contains(&t) {
                            break;
                        }
                        nodes.push(t);
                    }
                    if nodes.len() != p.count as usize {
                        continue;
                    }
                    let mut preferred = true;
                    let mut score = 0;
                    for (j, &t) in nodes.iter().enumerate() {
                        let value = self.b.habitat_score(
                            if p.id == "wood" {
                                self.trees[(5 * j) % 8]
                            } else {
                                p.id
                            },
                            t,
                        );
                        score += value;
                        if value < if p.kind == 8 || p.kind == 16 { 3 } else { 1 } {
                            preferred = false;
                        }
                    }
                    if !preferred {
                        options.push((score, nodes));
                    } else if self.claim(s, p, &nodes, 0, true) {
                        chosen = Some(nodes);
                        break;
                    }
                }
                options.sort_by_key(|(score, _)| -score);
                if chosen.is_none() {
                    chosen = options
                        .into_iter()
                        .map(|(_, v)| v)
                        .find(|v| self.claim(s, p, v, 0, true));
                }
                let Some(nodes) = chosen else {
                    break;
                };
                for &t in &nodes {
                    fringe.insert(t);
                    for d in 0..4 {
                        fringe.insert(self.neighbor(t, d));
                    }
                }
                claims.push(nodes);
            }
            if claims.len() == starts.len() {
                return starts
                    .iter()
                    .zip(claims)
                    .all(|(s, c)| self.claim(s, p, &c, 0, false));
            }
        }
        false
    }
    pub(super) fn place(
        &mut self,
        s: &PlayerStartSlot,
        p: Patch,
        bearing: i32,
        orientation: usize,
    ) -> bool {
        let radius = (p.inner + p.outer) / 2;
        let (ix, iy) = (
            s.tile_x + radius * cos_deg_milli(bearing) / 1000,
            s.tile_y + radius * sin_deg_milli(bearing) / 1000,
        );
        let b = self.b;
        let others = || b.starts.iter().filter(|o| o.player_index != s.player_index);
        if others().all(|o| {
            (o.tile_x - s.tile_x).pow(2) + (o.tile_y - s.tile_y).pow(2) > (2 * p.outer).pow(2)
        }) {
            let mut offsets = vec![];
            for dy in -3i32..=3 {
                for dx in -3..=3 {
                    let d = dx * dx + dy * dy;
                    if d <= 9 {
                        offsets.push((d, dy, dx));
                    }
                }
            }
            offsets.sort_unstable();
            for (_, dy, dx) in offsets {
                let (x, y) = (ix + dx, iy + dy);
                if self.free(s, p, x, y) && self.try_anchor(s, p, y * b.w + x, orientation, false) {
                    return true;
                }
            }
        }
        let mut candidates = vec![];
        for y in 0.max(s.tile_y - p.outer)..=(b.h - 1).min(s.tile_y + p.outer) {
            for x in 0.max(s.tile_x - p.outer)..=(b.w - 1).min(s.tile_x + p.outer) {
                if !self.free(s, p, x, y) {
                    continue;
                }
                let enemy = others()
                    .map(|o| (x - o.tile_x).pow(2) + (y - o.tile_y).pow(2))
                    .fold(b.w * b.w + b.h * b.h, i32::min);
                let home = (x - s.tile_x).pow(2) + (y - s.tile_y).pow(2);
                let t = y * b.w + x;
                let score = (x - ix).pow(2) + (y - iy).pow(2) + 3 * 0.max(home - enemy)
                    - b.habitat_score(if p.id == "wood" { self.trees[0] } else { p.id }, t);
                candidates.push((score, t));
            }
        }
        candidates.sort_unstable();
        for flexible in [false, true] {
            for &(_, t) in &candidates {
                if self.try_anchor(s, p, t, orientation, flexible) {
                    return true;
                }
            }
        }
        false
    }
}
