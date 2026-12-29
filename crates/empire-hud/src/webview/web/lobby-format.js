const numerals = ['一', '二', '三', '四', '五', '六', '七', '八'];

export function sizeName({ seats, teamSize, freeForAll }) {
  if (freeForAll) return numerals[seats - 1] + '国争霸';
  if (teamSize === 2 && seats === 4) return '组队对决';
  if (teamSize > 1) return `${seats / teamSize} 对 ${teamSize}`;
  return seats === 2 ? '双人对决' : numerals[seats - 1] + '人混战';
}

// A room's accepted team edits and diplomacy rules override the map defaults.
export function roomDescription({ seats, config }, size) {
  const counts = new Map();
  for (const { team } of seats) counts.set(team, (counts.get(team) ?? 0) + 1);
  const formation = size?.freeForAll && counts.size === seats.length
    ? sizeName(size) : [...counts.values()].join(' 对 ');
  return [formation, config.diplomacyLocked ? '锁定外交' : '自由外交', `种子 ${config.seed}`,
    config.allowCoRule ? '允许共管' : '独立席位', config.allowAutopilot ? '允许副官' : '禁用副官'].join('　·　');
}

// Joining by code, unlike hosting, has no known map until the relay replies.
export const maxSeats = maps => Math.max(...maps.flatMap(m => m.sizes.map(s => s.seats)));
