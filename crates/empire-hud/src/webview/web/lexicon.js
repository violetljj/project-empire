// The terms are examples and definitions, never an alternative rule engine.
// Use the same clock, truce and visible occupation sample as the field controls.
import { treatyTime } from './treaty.js';
import { province, timeAt } from './race-reading.js';

export function fieldWords(state) {
  const truce = treatyTime(state);
  const occupied = state?.regions?.find(r => r.capture && Number.isFinite(r.occupiedValuePermille));
  const weight = occupied ? '如当前占领地，每面折 ' + province(occupied.occupiedValuePermille) + ' 区。'
    : '占领地按权重折算，与产值无关。';
  const offer = truce.offer ? '本局国书有效 ' + Math.ceil(truce.offer / truce.tps) + ' 秒。' : '来信倒数是答复时限。';
  const peace = truce.truce != null ? '议和后停战 ' + truce.duration + '，期间不能再宣战。' : '停战期间不能再宣战。';
  const { trial, hegemony } = state ?? {};
  const t = hegemony?.targets;
  const caravan = hegemony?.canTrade === false
    ? '本国没有商车。可截击对手商车，现货交易不算跑商。'
    : '选商车，右击可交易的商驿或市场。载货回家才入账，买卖现货不算跑商。';
  const timing = trial
    ? trial.needsRoute
      ? ['累计护商', '撤防会暂停护商，恢复后接着算。']
      : ['连续驻守', '本段要求连续驻守。先看目标，丢掉据点会重新计时。']
    : t?.economyHold && t.routes
      ? ['商路中断', '受护线路要维持 ' + timeAt(t.economyHold, state, true) +
        '。' + (t.wealth ? '撤防或库存不足' : '撤防') + '会重置进度。']
      : ['沿线控旗', '通商收入与胜利条件是两回事。以本局目标为准。'];
  return [
    ['钱粮与城镇', 'food', [
      ['库存', '现在能用的资源。货还在路上，就没进库存。'],
      ['采集量', '本局累计采得的资源。花掉粮食，采集量不变。'],
      ['繁荣', '反映城镇发展，影响升代。它不是一种可花的资源。'],
      ['现货与牌价', '在市场直接买卖资源。买价和卖价不同，成交后可能变价。'],
      ['跑商', caravan],
    ]],
    ['部队与旗位', 'swords', [
      ['人口', '已用人口 / 人口上限。居民也占人口，不是军队人数。'],
      ['兵数与战力', '兵数是人数，战力是估算。兵种克制、阵形和地形会改变战果。'],
      ['归属与实控', '夺旗可取得实控权，但地契未必归你。议和割地能改写归属。'],
      ['有效旗权', '用于比较控地进度。' + weight],
      ['驻守', '旗下要留兵。路过不算，坚守能避免追敌离岗。未控旗时要先夺旗。'],
    ]],
    ['国书与时间', 'compass', [
      ['局内时间', '看顶栏时钟。用两倍速时，局内 1 分钟只需要现实中的 30 秒。'],
      ['累计与剩余', '累计是已完成的时间，剩余是还差多久。' +
        (t?.leadDecay && !trial ? '控地被追平时，进度会回退。' : '')],
      timing,
      ['答复与停战', state?.diplomacy?.locked ? '本局外交受限，不能按一般和约规则议和。' : offer + peace],
      ['结盟与解盟', state?.diplomacy?.locked ? '本局锁定外交，不能临时结盟。' :
        '在列国选择对象。单方示好不保证停战，双方都同意才结盟。解盟后要另行宣战。'],
      ['现报与旧报', '旧报只代表上次所见。派人重新侦察，才能确认守军和旗位现况。'],
    ]],
  ];
}

export function lexicon(state, esc, hudIcon) {
  return fieldWords(state).map(([title, icon, rows]) => `<section><h3>${hudIcon(icon)}${title}</h3>
    <dl>${rows.map(([term, text]) => `<div><dt>${term}</dt><dd>${esc(text)}</dd></div>`).join('')}</dl>
  </section>`).join('');
}
