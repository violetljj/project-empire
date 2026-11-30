use super::*;

#[derive(Deserialize)]
pub(super) struct TacticalFixtures {
    pub(super) registry: Value,
    pub(super) config: Configuration,
    pub(super) id: BTreeMap<String, u32>,
    pub(super) tests: Vec<TacticsCase>,
}

#[derive(Deserialize)]
pub(super) struct Configuration {
    pub(super) seed: i64,
    pub(super) width: i32,
    pub(super) height: i32,
    pub(super) placements: Vec<MapEntityPlacement>,
    pub(super) players: Vec<ReplayPlayer>,
}

#[derive(Deserialize)]
pub(super) struct TacticsCase {
    pub(super) name: String,
    pub(super) difficulty: AIDifficulty,
    pub(super) turns: Vec<Turn>,
}

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) enum TacticalAction {
    Focus,
    BreakFocus,
    Skirmish,
    Engage,
    Regroup,
    Scout,
    ProtectScout,
    Abilities,
    Treaty,
    Countdown,
    Posture,
    Diplomacy,
    Edict,
    AgeAdvance,
    Shelter,
    Harvest,
    Repair,
    Intent,
    BuildSite,
    LandmarkSite,
    ResumeSite,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Turn {
    pub(super) tick: u32,
    pub(super) op: TacticalAction,
    pub(super) targets: Vec<String>,
    #[serde(default)]
    pub(super) hidden_own: Vec<String>,
    pub(super) focus: Option<String>,
    #[serde(default)]
    pub(super) edits: BTreeMap<String, EntityChanges>,
    #[serde(default)]
    pub(super) handoff: bool,
    pub(super) treaty: Option<i32>,
    pub(super) clock: Option<VictoryCountdown>,
    pub(super) age: Option<AgeId>,
    pub(super) diplomacy: Option<DiplomaticInput>,
    pub(super) funds: Option<ResourceBundle>,
    pub(super) prestige: Option<i32>,
    pub(super) active_edict: Option<String>,
    pub(super) expected: Vec<SimCommand>,
    pub(super) scout_goal: Option<Vec2i>,
    pub(super) focus_enemy: Option<i32>,
    pub(super) objective: Option<u32>,
    pub(super) resources: Vec<u32>,
    pub(super) contacts: Vec<Contact>,
    pub(super) countdown: Option<Plan>,
    pub(super) countdown_wake: Option<u32>,
    pub(super) treaty_wake: Option<u32>,
    pub(super) posture_plan: Option<PosturePlan>,
    pub(super) edict: Option<String>,
    pub(super) advance: Option<String>,
    pub(super) assignments: Option<Vec<Assignment>>,
    pub(super) inspected_sources: Option<Vec<SourceRow>>,
    pub(super) intent: Option<IntentRow>,
    pub(super) build_site: Option<SiteRequest>,
    pub(super) lot: Option<LotRow>,
    pub(super) worker_wake: bool,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct SiteRequest {
    pub(super) definition: String,
    pub(super) anchor: Option<String>,
    #[serde(default)]
    pub(super) inner_city: bool,
    #[serde(default)]
    pub(super) accept_landmark: bool,
}

#[derive(Debug, PartialEq, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct LotRow {
    pub(super) landmark_tile: Vec2i,
    pub(super) builder_ids: Vec<u32>,
}

pub(super) type IntentRow = (
    empire_contracts::generated::StrategicIntent,
    Option<u32>,
    Option<empire_contracts::generated::CampaignDirectiveKind>,
    bool,
);

pub(super) type SourceRow = (
    u32,
    empire_contracts::generated::ResourceType,
    i32,
    i64,
    i64,
    i32,
    i32,
    u32,
);

#[derive(Debug, PartialEq, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Assignment {
    pub(super) worker_id: u32,
    pub(super) job: Option<empire_contracts::generated::ResourceType>,
    pub(super) node: Option<u32>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct EntityChanges {
    pub(super) x: Option<i32>,
    pub(super) y: Option<i32>,
    pub(super) hp: Option<i32>,
    pub(super) action: Option<EntityActionState>,
    pub(super) construction_percent: Option<i32>,
}

pub(super) fn edit_entity(entity: &mut VisibleEntityView, changes: &EntityChanges) {
    entity.x = changes.x.unwrap_or(entity.x);
    entity.y = changes.y.unwrap_or(entity.y);
    entity.hp = changes.hp.unwrap_or(entity.hp);
    entity.action = changes.action.unwrap_or(entity.action);
    if let Some(percent) = changes.construction_percent {
        entity.is_complete = percent >= 100;
        entity.construction_work_total = 100;
        entity.construction_work_done = percent;
    }
}

#[derive(Debug, PartialEq, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Contact {
    pub(super) id: u32,
    pub(super) vacated: bool,
    pub(super) last_seen: u32,
}

#[derive(Debug, PartialEq, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Plan {
    pub(super) mode: String,
    pub(super) target: Option<Vec2i>,
    pub(super) anchor: Option<u32>,
    pub(super) visible_target: Option<u32>,
}

#[derive(Debug, PartialEq, Deserialize)]
pub(super) struct PosturePlan {
    pub(super) threat: Option<u32>,
    pub(super) stance: Posture,
    pub(super) branch: Option<String>,
}

#[derive(Deserialize)]
pub(super) struct DiplomaticInput {
    pub(super) personality: DiplomaticPersonality,
    pub(super) power: i32,
    pub(super) weariness: i32,
    pub(super) rivals: Vec<RivalChanges>,
    #[serde(default)]
    pub(super) attackers: Vec<i32>,
    #[serde(default)]
    pub(super) human: BTreeSet<i32>,
    #[serde(default)]
    pub(super) offers: Vec<DiplomaticOffer>,
    #[serde(default)]
    pub(super) locked: bool,
    pub(super) funds: Option<ResourceBundle>,
    pub(super) reserve: Option<ResourceBundle>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct RivalChanges {
    pub(super) power: i32,
    pub(super) our_stance: Option<DiplomaticStance>,
    pub(super) their_stance: Option<DiplomaticStance>,
}

pub(super) fn harvest_fixture_sources<'a>(
    frame: &'a TacticalFrame<'_>,
    ids: &BTreeMap<String, u32>,
) -> Vec<HarvestSource<'a>> {
    use empire_contracts::generated::{EntityDefFootprintShape, ResourceType};
    let allowed = [ids["nearOre"], ids["timber"], ids["berries"]];
    let home = frame.home.expect("capital");
    frame
        .resources
        .reports()
        .filter(|r| allowed.contains(&r.id))
        .filter_map(|node| {
            let def = frame.view.resolved_defs.get(&node.def_id)?;
            let kind = def.resource_node.as_ref()?.resource_type;
            let is_wood = kind == ResourceType::Wood;
            let haul: i64 = if is_wood { 1800 } else { 2500 };
            let radius = def
                .footprint
                .radius_milli
                .unwrap_or_else(|| def.footprint.tiles_x.unwrap_or(1) * 500);
            Some(HarvestSource {
                node,
                kind,
                farm: false,
                depot_id: home.id,
                capacity: if is_wood { 2 } else { 3 },
                circular: def.footprint.shape == EntityDefFootprintShape::Circle,
                face_radius: radius + 240,
                productivity: 100,
                yield_bonus: 0,
                rate_pct: if node.id == ids["nearOre"] { 120 } else { 100 },
                haul,
                haul_squared: i128::from(haul).pow(2),
            })
        })
        .collect()
}
