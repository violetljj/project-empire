import { AGE_ORDER, SIM_TPS, type EntityRenderState, type PlayerHudState } from '@empire/contracts';
import { canAfford, COST_GLYPHS, formatCostHtml, type CommandButton } from '../app/command-card.js';
import { game, getMarketFeePercent, registry, sendCommand, showToast, sound } from '../app/game-state.js';

type AddButton = (card: CommandButton) => void;

export function addCivicCommands(buildings: EntityRenderState[], p0: PlayerHudState, add: AddButton): void {
  const playerId = game.localPlayerId;
  const hosts = buildings.filter(b => registry.getEntity(b.defId).garrison);
  if (hosts.length) {
    const count = hosts.reduce((n, b) => n + (b.garrisonCount ?? 0), 0);
    const wall = hosts.every(b => registry.getEntity(b.defId).tags.includes('wall'));
    add({ id: 'ungarrison', title: wall ? '撤离城墙' : '全员出城', explicitKey: 'U',
      disabled: count === 0, status: count ? `驻军 ${count} 人` : '无驻军',
      stateMark: count ? 'set' : undefined, fallbackIconKey: 'garrison',
      costHtml: '让所选建筑内的全部驻军撤出。',
      onClick: () => {
        for (const b of hosts) if (b.garrisonCount) sendCommand({ type: 'ungarrison', playerId, buildingId: b.id });
      } });
  }
  const towns = buildings.filter(b => registry.getEntity(b.defId).tags.includes('town_center'));
  if (towns.length) {
    const active = towns.every(b => b.townBellActive);
    add({ id: 'town-bell', title: active ? '解除复工' : '警钟避难', active, explicitKey: 'V',
      status: active ? '避难中' : '召回村民', costHtml: '召集附近村民在城镇中心避难，解除后恢复原工作', fallbackIconKey: 'bell',
      onClick: () => {
        for (const b of towns) if (!!b.townBellActive === active) sendCommand({ type: 'town_bell', playerId, buildingId: b.id, ring: !active });
        sound.playTownBell();
      } });
  }
  if (buildings.some(b => registry.getEntity(b.defId).resourceNode?.isFarm || ['mill', 'granary', 'ovoo_pasture'].includes(b.defId))) {
    add({ title: '农田自动续耕', active: !!p0.autoReseedFarms, fallbackIconKey: 'food',
      status: p0.autoReseedFarms ? '已开启' : '未开启',
      costHtml: p0.autoReseedFarms ? '已开启，点击关闭' : '耗尽时按农田造价扣木续种，点击开启',
      onClick: () => sendCommand({ type: 'toggle_auto_reseed', playerId, enabled: !p0.autoReseedFarms }) });
  }
  const gates = buildings.filter(b => registry.getEntity(b.defId).footprint.isGate);
  if (gates.length) {
    const locked = gates.every(b => b.gateLocked);
    add({ id: 'gate-lock', title: locked ? '解锁城门' : '锁定城门', active: locked, status: locked ? '已锁定' : '可通行',
      fallbackIconKey: 'shield', costHtml: locked ? '恢复友军通行' : '关门并禁止所有地面单位通行',
      onClick: () => {
        for (const b of gates) if (!!b.gateLocked === locked) sendCommand({ type: 'toggle_gate_lock', playerId, buildingId: b.id, locked: !locked });
        sound.playGateToggle();
      } });
  }
  const prices = game.latestSnapshot?.marketPrices;
  if (!prices || !buildings.some(b => registry.getEntity(b.defId).tags.includes('market'))) return;
  const fee = getMarketFeePercent(p0);
  for (const [resource, glyph] of COST_GLYPHS) {
    if (resource === 'gold') continue;
    for (const action of ['buy', 'sell'] as const) {
      const buying = action === 'buy';
      const gold = buying ? prices[resource] : Math.floor(prices[resource] * (100 - fee) / 100);
      const affordable = buying ? p0.resources.gold >= gold : p0.resources[resource] >= 100;
      const label = `${buying ? '买' : '卖'}100${glyph}`;
      add({ title: label, affordable, fallbackIconKey: resource,
        costHtml: `<span class="cost-item" data-resource="gold">${gold}<i class="r-gold">金</i></span>`,
        costLabel: buying ? '支付' : `实收 · 费率 ${fee}%`,
        onClick: () => {
          if (!affordable) { sound.playError(); showToast('库存不足，无法完成这笔交易', 'warn'); return; }
          sendCommand({ type: 'market_trade', playerId: game.localPlayerId, action, resource, amount: 100 });
          sound.playTributeCoins();
        },
      });
    }
  }
}


export function addTurretCommands(buildings: EntityRenderState[], player: PlayerHudState, add: AddButton): void {
  for (const turret of registry.turretUpgrades.values()) {
    const hosts = buildings.filter(b => turret.applicableTags.some(t => registry.getEntity(b.defId).tags.includes(t)));
    const available = hosts.filter(b => !b.pendingTurretUpgrade && !b.turretUpgrade);
    const chosen = !available.length;
    const pending = hosts.some(b => b.pendingTurretUpgrade === turret.id);
    if (chosen && !pending && !hosts.some(b => b.turretUpgrade === turret.id)) continue;
    const unlocked = AGE_ORDER.indexOf(player.age) >= AGE_ORDER.indexOf(turret.minAge);
    const ageName = registry.getAge(turret.minAge).displayName;
    const cost = { ...turret.cost };
    for (const [key] of COST_GLYPHS) cost[key] *= available.length || 1;
    const affordable = canAfford(player.resources, cost);
    add({ id: 'turret:' + turret.id, title: chosen ? turret.displayName : '安装 ' + turret.displayName,
      shortTitle: turret.displayName, subject: { kind: 'turret', id: turret.id },
      costHtml: formatCostHtml(cost, player.resources), affordable: chosen ? undefined : affordable,
      active: chosen || undefined, disabled: chosen || !unlocked,
      status: chosen ? (pending ? '安装中' : '已安装') : available.length > 1 ? `${available.length} 座` : undefined,
      stateMark: chosen ? pending ? 'pending' : 'done' : undefined,
      requiredAge: !chosen && !unlocked ? ageName : undefined, reason: !chosen && unlocked && !affordable ? '安装资源不足' : undefined,
      tooltipHtml: `<strong>${turret.displayName}</strong><div class="tip-desc">${turret.description}</div>
        <div class="tip-desc">每座建筑限装一项 · ${Math.ceil(turret.researchTicks / SIM_TPS)} 秒</div>`,
      onClick: () => {
        if (!affordable) { sound.playError(); showToast('炮塔安装资源不足', 'warn'); return; }
        for (const b of available) sendCommand({ type: 'upgrade_turret', playerId: player.playerId, buildingId: b.id, turretId: turret.id });
      } });
  }
}
