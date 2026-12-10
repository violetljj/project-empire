const keywords = new Set([
  'as', 'async', 'await', 'break', 'const', 'continue', 'dyn', 'else',
  'enum', 'extern', 'false', 'fn', 'for', 'gen', 'if', 'impl', 'in', 'let',
  'loop', 'match', 'mod', 'move', 'mut', 'pub', 'ref', 'return', 'static',
  'struct', 'trait', 'true', 'type', 'unsafe', 'use', 'where', 'while', 'yield',
]);

function words(name: string) {
  return name.replace(/([A-Z]+)([A-Z][a-z])/g, '$1_$2')
    .replace(/([a-z0-9])([A-Z])/g, '$1_$2')
    .split(/[^a-zA-Z0-9]+/).filter(Boolean).map(word => word.toLowerCase());
}

export function pascal(name: string): string {
  return words(name).map(word => word[0]?.toUpperCase() + word.slice(1)).join('');
}

export function snake(name: string): string {
  return words(name).join('_');
}

export function fieldName(owner: string, name: string): string {
  if (owner === 'TriggerStep' && name === 'type') {
    return 'kind';
  }
  const identifier = snake(name);
  if (/^(self|super|crate)$/.test(identifier)) {
    return identifier + '_value';
  }
  return keywords.has(identifier) ? 'r#' + identifier : identifier;
}

export function childName(owner: string, key: string): string {
  const known: Readonly<Record<string, string>> = {
    'MapBridge.style': 'MapBridgeStyle',
    'TriggerDef.conditions': 'TriggerStep',
    'TriggerDef.actions': 'TriggerStep',
    'NetSeatState.occupant': 'NetSeatOccupant',
    'NetRoomState.phase': 'NetRoomPhase',
    'ClientNetMessageUpdateSeat.occupant': 'NetSeatOccupantPatch',
    'ClientNetMessageCreateRoom.config': 'NetRoomConfigPatch',
    'ClientNetMessageUpdateRoomConfig.config': 'NetRoomConfigPatch',
    'ClientNetMessageSetMatchSpeed.speed': 'MatchSpeed',
    'ReplayDocument.players': 'ReplayPlayer',
    'ReplayDocument.checksums': 'ReplayChecksum',
  };
  return known[owner + '.' + key] ?? owner + pascal(key);
}

export function integerType(path: readonly string[]): string {
  const [root] = path;
  const field = path.at(-1) ?? '';
  // A shared wire integer is emitted at its own root, without the tick/hash field name.
  if (root === 'U32') return 'u32';
  if (field === 'seed') {
    // JS seeds permit any safe signed integer, including the full unsigned 32-bit range.
    return 'i64';
  }
  if (root && ['MapDocument', 'MapGeneratorConfig', 'MapBridge', 'MapEntityPlacement', 'PlayerStartSlot'].includes(root)) {
    return 'i32';
  }
  if (path.includes('hashes') || /^(stateHash|tick|turn|ticks|startTick|deathTick|finalTick|currentTurn|turnTicks|pipelineDepth)$/.test(field)) {
    return 'u32';
  }
  if (/^(entityId|entityIds|builderIds|targetEntityId|resourceEntityId|buildingId)$/.test(field)) {
    return 'u32';
  }
  if (root === 'DesktopHudPasture' && field === 'pastureId') {
    return 'u32';
  }
  if (root === 'DesktopHudSaveSlot' && field === 'savedAt') {
    return 'u64';
  }
  if (root === 'DesktopHudSummary') {
    if (field === 'durationMs') return 'u64';
    if (field === 'unitsTrained' || field === 'buildingsBuilt') return 'u32';
  }
  return 'i32';
}
