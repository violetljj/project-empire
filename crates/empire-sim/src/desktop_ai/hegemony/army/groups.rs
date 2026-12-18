use super::{Group, distance, point};
use crate::{desktop_ai::coordinator::hegemony::soldier, engine::PlayerView};

pub(super) fn collect<'a>(
    view: &'a PlayerView,
    split_for_trade: bool,
    reserved: &std::collections::BTreeSet<u32>,
) -> Vec<Group<'a>> {
    let own = |id: u32| {
        view.own_entities
            .binary_search_by_key(&id, |actor| actor.id)
            .is_ok()
    };
    let mut groups: Vec<_> = view
        .regiments
        .iter()
        .filter_map(|regiment| {
            let members: Vec<_> = regiment
                .members
                .iter()
                .filter_map(|&id| u32::try_from(id).ok())
                .filter(|&id| own(id))
                .collect();
            (!members.is_empty() && !members.iter().any(|id| reserved.contains(id))).then(|| {
                Group {
                    members,
                    at: regiment.center.clone(),
                    formation: Some(regiment.formation),
                    regiment: Some(regiment),
                }
            })
        })
        .collect();
    let spare = view.own_entities.iter().filter(|actor| {
        actor.regiment_id.is_none() && soldier(view, actor) && !reserved.contains(&actor.id)
    });
    let regiments = groups.len();
    for actor in spare {
        let at = point(actor);
        if let Some(group) = groups[regiments..].iter_mut().find(|group| {
            // A levy on the other bank is not a reinforcement already here.
            // Keep real regiments intact and form local bands only for loose troops.
            let limit = if split_for_trade { 4 } else { 10 };
            group.members.len() < limit && distance(&group.at, &at) <= 7_000_i64.pow(2)
        }) {
            group.members.push(actor.id);
        } else {
            groups.push(Group {
                members: vec![actor.id],
                at,
                formation: None,
                regiment: None,
            });
        }
    }
    groups
}
