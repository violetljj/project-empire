import type { AgeDef, ResourceBundle } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { fieldingFirstWave, wonderStoneReserve } from './macro-expansion.js';

const goods = ['food', 'wood', 'stone'] as const;
type Good = typeof goods[number];

/** Market lots settle immediately against a shared quote. The player view exposes
 * stock, not that quote. Reserve its legal ceiling and observe the actual balance
 * next decision before promising the proceeds to a producer. */
export class MarketExchange {
  private next = 0;

  run(frame: AIFrame, demand: ResourceBundle, age?: AgeDef, advanceReady = false): void {
    const { view, budget } = frame;
    if (frame.crisis || !frame.rules.microDepth || view.tick < this.next || !frame.own.some(e =>
      (e.constructionProgress ?? 1) >= 1 && frame.defs.get(e.defId)?.tags.includes('market'))) return;
    const stock = budget.funds;
    if (age && budget.canAfford(age.advanceCost) && (view.age !== 'castle' || advanceReady)) return;
    const hasAgeGold = !!age && stock.gold >= age.advanceCost.gold + 500;
    const fundedAge = advanceReady && hasAgeGold;
    const imminent = !!age && (stock.food + 400 >= age.advanceCost.food || fundedAge);
    // Keep the Castle deposit. Imperial is discretionary until the army and
    // the timber economy have their operating stock.
    const secondLine = fieldingFirstWave(frame) && stock.food >= 150;
    const ageGold = age && (view.age === 'feudal' || imminent || hasAgeGold) && (!secondLine || fundedAge) ? age.advanceCost.gold : 0;
    const ageFood = age && (view.age === 'feudal' || imminent) ? age.advanceCost.food : 0;
    const surplus = Math.max(0, stock.gold - ageGold);
    const operatingFood = 250 + 5 * Math.min(30, frame.workers.length);
    const reserve = surplus >= 1000 ? Math.min(1800, Math.trunc(surplus / 2)) : 0;
    const targetFood = Math.max(operatingFood, ageFood, reserve);
    let targetWood = Math.max(260 + 4 * Math.min(30, frame.workers.length), reserve);
    const centers = frame.own.filter(e => frame.defs.get(e.defId)?.production?.canAdvanceAge);
    const tc = centers.length === 1 && frame.workers.length >= 17 && stock.food >= operatingFood &&
      frame.defs.get(centers[0]!.defId)?.cost;
    let targetStone = tc && stock.wood >= tc.wood ? tc.stone : 0;
    let wonderGold = 0;
    if (reserve && (view.age === 'castle' || view.age === 'imperial')) {
      const castle = frame.buildings.find(d => d.tags.includes('castle'));
      const needsCastle = castle && !frame.own.some(e => e.defId === castle.id);
      if (needsCastle && castle.cost) targetStone = Math.max(targetStone, castle.cost.stone);
      if (view.age === 'imperial' && frame.army.length >= 2 * frame.rules.attackSize &&
          !frame.own.some(e => frame.defs.get(e.defId)?.tags.includes('wonder'))) {
        const cost = frame.buildings.find(d => d.tags.includes('wonder'))?.cost;
        if (cost) {
          // Complete the wonder's own bill and the reserve the builder needs for its castle.
          targetStone = Math.max(targetStone, cost.stone + wonderStoneReserve(frame));
          targetWood = Math.max(targetWood, cost.wood);
          wonderGold = cost.gold;
        }
      }
    }
    const targets = { food: targetFood, wood: targetWood, stone: targetStone };
    const castleFund = view.age === 'feudal' && age && frame.workers.length >= 12 &&
      frame.own.filter(e => frame.defs.get(e.defId)?.age === view.age && frame.defs.get(e.defId)?.kind === 'building').length >=
        age.requiredPreviousAgeBuildings;
    const shortages = goods.filter(k => targets[k] > stock[k]).sort((a, b) => {
      // Buy timber for an imminent housing block. Once both prerequisites are
      // laid, direct the treasury into Castle instead of financing every side project.
      const urgency = (k: Good) => k === 'food' && fundedAge && stock.food < ageFood ? 7 :
        k === 'wood' && ((stock.wood < 50 && view.population >= view.populationCap - 2) ||
        (secondLine && stock.wood < 210)) ? 6 :
        k === 'food' && (stock.food < 100 || castleFund) ? 5 : k === 'wood' && stock.wood < 160 ? 4 :
        k === 'food' && stock.food < operatingFood ? 3 : k === 'stone' ? 2 : 1;
      return urgency(b) - urgency(a) || targets[b] - stock[b] - targets[a] + stock[a] || demand[b] - demand[a];
    });
    const buy = shortages[0];
    const urgent = buy && stock[buy] < 100 && stock.gold >= 550 && !imminent && !castleFund;
    const purse = urgent && !wonderGold ? Math.max(surplus, Math.min(300, stock.gold)) : Math.max(0, surplus - wonderGold);
    if (buy && (purse >= 300 || (purse >= 150 && castleFund && buy === 'food') ||
        (purse >= 100 && stock.gold >= 550 && stock[buy] < 150))) {
      const lots = Math.min(surplus >= 1200 ? 15 : 8, Math.ceil((targets[buy] - stock[buy]) / 100),
        Math.max(1, Math.floor(purse / 300)));
      const cost = { food: 0, wood: 0, gold: Math.min(purse, 300 * lots), stone: 0 };
      if (budget.issue({ type: 'market_trade', playerId: view.playerId, action: 'buy', resource: buy, amount: 100 * lots }, cost)) {
        this.next = view.tick + (surplus >= 1200 ? 20 : 45);
      }
      return;
    }
    const wantGold = Math.max(120, wonderGold, ageGold + (castleFund && stock.food < targetFood ? 200 : 0));
    if (stock.gold >= wantGold && !buy) return;
    // A distant second TC is not a payable bill when the timber is missing.
    // Liquidate its stone for the final food lots of a funded Castle advance.
    const finishAge = castleFund && imminent && stock.food < ageFood && !targetStone;
    const keep = { food: targetFood, wood: targetWood,
      stone: finishAge ? age.advanceCost.stone : castleFund ? 100 : Math.max(180, targetStone) };
    const donor = goods.filter(k => k !== buy && stock[k] >= keep[k] + (castleFund ? 100 : 200))
      .sort((a, b) => stock[b] - keep[b] - stock[a] + keep[a])[0];
    if (!donor || (stock.gold >= wantGold && stock[donor] < 850)) return;
    const amount = 100 * Math.min(6, Math.floor((stock[donor] - keep[donor]) / 100),
      Math.max(2, Math.ceil((wantGold - stock.gold) / 70)));
    const cost = { food: 0, wood: 0, gold: 0, stone: 0, [donor]: amount };
    if (budget.issue({ type: 'market_trade', playerId: view.playerId, action: 'sell', resource: donor, amount }, cost)) {
      this.next = view.tick + 45;
    }
  }
}
