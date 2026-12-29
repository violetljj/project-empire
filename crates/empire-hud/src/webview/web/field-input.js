import { lastWatch } from './race-reading.js';
import { binding, guardNames, placeStrip, reading, stances } from './field-reading.js';
import { siteMark, subjectMark, setMark } from './field-filigree.js';
import { districtGuide } from './field-halo.js';

const TARGET = {
  deploy_line: '两点布阵', deploy_end: '两点布阵',
  attack_ground: '轰击地面', attack_move: '攻击移动', patrol: '巡逻往返',
  rally: '设置集结点', land: '指定登陆点', flare: '标记战场',
};
const DIRECTIONS = ['→', '↘', '↓', '↙', '←', '↖', '↑', '↗'];
// Only orders never sent locally. A movement warning is not a refusal;
// authoritative rejections already have their own native audio event.
const REFUSED = new Set(['invalid', 'lost', 'short_line', 'changed', 'host_stopped']);

function describe({ phase, count }) {
  switch (phase) {
    case 'sent': return ['已发令', '指令含 ' + count + ' 个单位'];
    case 'append': return ['已发追加令', '指令含 ' + count + ' 个单位'];
    case 'stop': return ['已发停止令', '取消所选单位后续行动'];
    case 'obstacle': return ['已发令', '目标或通路受阻，试点附近空地', true];
    case 'stationary': return [count + ' 个单位仍在原地', '发令已过 3 秒，检查通路', true];
    case 'invalid': return ['未发令', '此处不能执行该指令', true];
    case 'host_stopped': return ['未发令', '对局已停止接收指令', true];
    case 'changed': return ['已取消', '所选单位发生变化', true];
    case 'crisis_ended': return ['未换队', '这支队伍的警报已结束', true];
    case 'lost': return ['未发令', '目标已失效', true];
    case 'short_line': return ['未布阵', '起点和终点至少相隔 1.5 格', true];
  }
}

function mining({ kind, base, deposit }, preview) {
  const metal = kind === 'stone' ? '石' : '金';
  if (!deposit) return ['基础 · 每批 ' + base + ' ' + metal, '营地与富' + metal + '矿共边可增产'];
  const { remaining, pct, low, high } = deposit;
  const batch = low === high ? low : low + '–' + high;
  const headline = '富' + metal + '矿 · ' + (preview ? pct + '%' : '余 ' + remaining);
  const final = remaining <= low;
  // A second deposit may border the same site. This is the end of the
  // currently observed vein, not necessarily of all boosted production.
  const hint = final ? '本矿末批 ' + batch + ' · 无富矿时每批 ' + base : '每批 ' + batch + ' · 运回才入账';
  return [headline, hint];
}

export function intentions({ guard, guardAlso, wildGuard, queue, guarding, counts, tab, subgroup, target, ore, crossesBarrier, blockedSlots }, site, short) {
  if (site?.building) {
    const { blocked, narrow, arcade } = site.risk ?? {};
    if (blocked) return ['可能封路', '检查地基边的出口', true];
    if (narrow) return ['通道变窄', '给车马多留一格', true];
    if (arcade) return ['拱廊可穿行', '敌骑也能通过，不能代替城门', true];
    if (site.ore && !site.issue) return mining(site.ore, true);
    if (tab === 'rotate') return ['Tab 旋转', '右键取消'];
    return;
  }
  if (blockedSlots) return [blockedSlots.join('/') + ' 个阵位受阻',
    target === 'deploy_end' ? '调整终点 · Esc 取消' : '阵形可能收窄 · 可分队布阵', true];
  if (crossesBarrier) return ['阵线横跨可见障碍',
    target === 'deploy_end' ? '调整终点 · Esc 取消' : '可缩短阵线或分队布阵', true];
  if (target === 'deploy_line') return ['两点布阵', '左键点起点 · Esc 取消'];
  if (target === 'deploy_end') return ['两点布阵', '左键点终点 · Esc 取消'];
  if (target && TARGET[target]) return [TARGET[target], '左键指定地点 · Esc 取消'];
  if (wildGuard) return ['野兽守旗', '先驱离或击倒，回旗会清空夺旗进度', true];
  if (guard) {
    const stops = guardNames({ guard, guardAlso });
    const pair = stops.join('、');
    const places = stops.length > 2 || stops.length === 2 && pair.length > 10
      ? guard + '等' + stops.length + '处' : pair;
    return [places + ' · 守商', '全队撤离可能断商', true];
  }
  if (ore && (ore.deposit || short)) return mining(ore, false);
  const stance = stances(counts);
  if (short && queue?.units) {
    const tail = queue.tail ? '终点 ' + queue.tail.map(Math.round).join('，') : queue.mixed ? '终点不同' : '末令指向目标';
    return [queue.units + ' 个单位 · 最长待行 ' + queue.longest + ' 步',
      [tail, stance.length === 1 ? stance[0] : '', binding('stop', 'S') + ' 停止'].filter(Boolean).join(' · ')];
  }
  // The switch already says “姿态不一”. Counts remain in its flyout.
  if (short && stance.length > 1) return ['', stance.join(' · ')];
  if (guarding) return [guarding + ' 个单位护卫中', binding('stop', 'S') + ' 停止'];
  if (short && tab === 'cycle') return [subgroup ? '已切到单一兵种' : '混编', 'Tab 轮选兵种'];
}

// One transition for the formation under the player's command. Engaged
// units can momentarily return to idle between strikes; require a sustained
// pause before reporting that fighting has stopped.
export function battleBeat() {
  let id, status, chasing, quiet, last, fought;
  return (state, field) => {
    const squad = state && !field.mixed && field.company != null &&
      state.regiments?.find(group => group.id === field.company);
    const { tick, names } = state || {};
    const before = status, pursuit = chasing;
    status = squad?.state;
    chasing = !!field.pursuing;
    if (!status || squad.id !== id) {
      id = squad?.id;
      quiet = last = null;
      fought = false;
      return;
    }
    const title = names?.[squad.defId] || '编队';
    const firstContact = !fought;
    const ready = last == null || tick-last > 50;
    let beat;
    if (['charging','engaged','charge_blocked'].includes(status)) fought = true;
    if (status !== 'idle') quiet = null;
    else if (fought && (quiet ??= tick) + 24 <= tick && ready) {
      beat = [title + ' · 交锋暂歇', '检查伤亡与后续军令'];
      fought = false;
    }
    if (chasing && !pursuit) beat = [title + ' · 追击撤军', '留意身后空隙'];
    if (status !== before) {
      if (status === 'charging') beat = [title + ' · 冲锋', '留意前方枪阵'];
      // A stationary archer line and a braced company meet the first wave
      // without a moving state. Do not repeat this after every firing gap.
      else if (status === 'engaged' && (before === 'moving' ||
        firstContact && ['idle','braced'].includes(before))) beat = [title + ' · 接战', '留意两翼'];
      else if (status === 'charge_blocked') beat = [title + ' · 冲锋受阻', '拉开距离，绕开枪阵', true];
      else if (status === 'braced' && before === 'moving') beat = [title + ' · 立枪', '正面拒骑'];
    }
    if (beat && (beat[2] || ready)) {
      last = tick;
      return beat;
    }
  };
}

export function createFieldInput({ send, hudIcon, onLayout }) {
  const $ = id => document.getElementById(id);
  const alarm = $('btn-under-attack');
  const crest = $('civ-crest-btn');
  const dock = $('command-panel');
  const district = districtGuide($('hud'));
  const cue = document.createElement('div');
  cue.id = 'field-signal';
  cue.hidden = true;
  cue.setAttribute('role', 'status');
  const label = document.createElement('strong'), line = document.createElement('span');
  const stamp = document.createElement('span');
  const seal = document.createElement('span');
  stamp.className = seal.className = 'field-imprint';
  stamp.hidden = seal.hidden = true;
  cue.append(label, stamp, line);
  $('sel-title').parentElement.append(seal);
  $('forecast-slip').after(cue);
  const rescue = document.createElement('div');
  rescue.id = 'front-rescue';
  rescue.hidden = true;
  rescue.className = 'hit';
  const watch = document.createElement('button');
  watch.type = 'button';
  watch.id = 'front-watch';
  watch.hidden = true;
  watch.className = 'hit';
  watch.innerHTML = hudIcon('retreat') + '<span><strong></strong><small></small></span>';
  const pick = document.createElement('button');
  pick.id = 'front-pick';
  pick.type = 'button';
  pick.textContent = '选队';
  pick.hidden = true;
  rescue.append(watch, pick);
  alarm.after(rescue);
  const name = watch.querySelector('strong'), retreat = watch.querySelector('small');
  const arrow = watch.querySelector('.hud-svg');
  new ResizeObserver(onLayout).observe(rescue);
  let state, placement, flashed, clock, pressed, previous, receipt, selectedKey, steps, combat;
  const beat = battleBeat();
  let frame = 0;
  function place() {
    frame = 0;
    if (!cue.hidden) placeStrip(cue);
  }
  function schedule() {
    if (!cue.hidden && !frame) frame = requestAnimationFrame(place);
  }
  window.addEventListener('resize', schedule);
  new ResizeObserver(schedule).observe(dock);
  // The fan is absolutely positioned and does not resize the dock.
  new MutationObserver(schedule).observe(dock, { subtree: true, attributeFilter: ['aria-expanded'] });
  const playing = () => state && !state.observing && !state.matchEnded && !state.defeated;
  function signal() {
    district.select(state,placement);
    const cramped = reading.field.crossesBarrier || reading.field.blockedSlots;
    const echo = !cramped || flashed?.[2] ? flashed : null;
    const watch = playing() && !state.review && !placement?.building && lastWatch(state);
    let data = playing() && (echo || intentions(reading.field, placement, !!steps)
      || (watch && ['最后一队', watch, true]));
    // Never cover a rejection, bottleneck or occupied doorway with a bonus.
    const fit = playing() && !echo && !placement?.risk?.blocked && !placement?.risk?.narrow &&
      !placement?.ore && siteMark(state,placement);
    setMark(stamp,fit);
    if (fit) data = [fit.label, data ? data.slice(0,2).join(' · ') : '',data?.[2]];
    cue.toggleAttribute('hidden', !data);
    if (data) {
      if (label.textContent !== data[0]) label.textContent = data[0];
      if (line.textContent !== data[1]) line.textContent = data[1];
      cue.toggleAttribute('data-risk', !!data[2]);
      cue.toggleAttribute('data-echo', !!echo);
      schedule();
    }
  }
  function showQueue() {
    clearTimeout(steps);
    steps = setTimeout(() => { steps = null; signal(); }, 5500);
  }
  function flash(data, fromBattle = false) {
    clearTimeout(clock);
    flashed = data;
    combat = fromBattle;
    if (data) clock = setTimeout(() => { flashed = null; signal(); }, data[2] ? 2450 : 1000);
  }
  function setLabel(element, name, value) {
    if (element.getAttribute(name) !== value) element.setAttribute(name, value);
  }
  function shortcuts() {
    const { tab, target } = reading.field;
    const key = binding('jump_to_attack', 'F3');
    const active = tab === 'cycle' || tab === 'rotate';
    const preferred = active ? key : 'Tab';
    if (alarm.querySelector('kbd').textContent !== preferred) {
      alarm.querySelector('kbd').textContent = preferred;
      onLayout();
    }
    setLabel(alarm, 'aria-keyshortcuts', active ? key : 'Tab ' + key);
    setLabel(alarm, 'title', preferred + ' 定位遇袭地点，连续点击轮切战线');
    const enabled = state?.actions?.find(a => a.id === 'target/attack_ground')?.enabled;
    const title = enabled ? '本国科技图志（当前 T 轰击地面）' : '本国科技图志（T）';
    setLabel(crest, 'title', title);
    setLabel(crest, 'aria-label', title);
    if (enabled) crest.removeAttribute('aria-keyshortcuts');
    else setLabel(crest, 'aria-keyshortcuts', 'T');
    for (const button of $('command-grid').querySelectorAll('.cmd-btn[data-id^="target/"]')) {
      const mode = button.dataset.id.slice(7);
      if (TARGET[mode]) setLabel(button, 'aria-pressed', String(mode === target || (mode === 'deploy_line' && target === 'deploy_end')));
    }
  }
  for (const button of [watch, pick]) {
    button.addEventListener('pointerdown', () => {
      pressed = { button, id: reading.field.crisis?.id };
    });
    button.addEventListener('click', event => {
      const crisis = reading.field.crisis;
      const same = pressed?.button === button && pressed.id === crisis?.id;
      pressed = null;
      if (!playing() || !crisis || (event.detail && !same)) return;
      if (button === watch) send({ type: 'jump', x: crisis.x, y: crisis.y });
      else if (crisis.pick) send({ type: 'pick_crisis', regimentId: crisis.id });
    });
  }
  function danger(crisis) {
    if (pressed?.id !== crisis?.id) pressed = null;
    if (watch.hidden === !!crisis) {
      rescue.hidden = watch.hidden = !crisis;
      onLayout();
    }
    pick.toggleAttribute('hidden', !crisis?.pick);
    if (!crisis) return;
    const { troops, full, withdrawing, threats, tenths, distance, dir } = crisis;
    const others = threats > 1 ? ' · 另' + (threats-1) + '队' : '';
    const state = withdrawing ? '后撤中' : tenths != null ? '将溃' : '动摇';
    const heading = crisis.name + ' ' + troops + '/' + full + ' · ' + state + others;
    const awaiting = withdrawing && distance === 0;
    const direction = awaiting || dir == null ? '' : DIRECTIONS[(dir + 8) % 8];
    // The engraving points down; rotate that one arrow into screen space.
    // A second, fixed arrow would sometimes suggest the opposite order.
    arrow.style.display = direction ? '' : 'none';
    if (dir != null) arrow.style.rotate = (dir * 45 - 90) + 'deg';
    const time = tenths == null ? '' : tenths === 0 ? ' · 时限已到' : ' · 余 ' + (tenths / 10).toFixed(1) + ' 秒';
    // Crossing the threshold and rallying are separate simulation steps.
    const guide = awaiting ? '撤距已足 · 等待整队'
      : (dir == null ? '背敌' : '') + '后撤 ' + (Math.ceil(distance / 100) / 10).toFixed(1) + ' 格' + time;
    if (name.textContent !== heading) name.textContent = heading;
    if (retreat.textContent !== guide) retreat.textContent = guide;
    watch.toggleAttribute('data-withdrawing', withdrawing);
    watch.toggleAttribute('data-many', threats > 1);
    watch.setAttribute('aria-label', '定位' + heading + '，' + direction + ' ' + guide);
    watch.title = '只定位' + crisis.name + ' · ' + binding('return_camera', 'Backspace') + ' 返回原镜头';
    if (crisis.pick) {
      pick.setAttribute('aria-label', '定位并选中' + heading + '，不下令');
      pick.title = '定位并选中这队' + crisis.name + '，不自动下令。沿退向实际走出距离才能稳住，横移或原地点令不会延长时限。';
    }
  }
  return {
    receive(msg) {
      if (msg?.type==='chart') return district.camera(msg.view);
      if (msg?.type==='map') {
        placement = undefined;
        district.camera(null);
        return;
      }
      if (msg?.type === 'archive_loaded') {
        state = previous = selectedKey = receipt = pressed = placement = null;
        clearTimeout(steps);
        steps = null;
        beat(null, {});
        reading.field = {};
        flash(null);
        danger(null);
        $('forecast-slip').hidden = true;
      } else if (msg?.type === 'field_input') {
        const before = reading.field;
        reading.field = msg;
        if (before.queue?.longest !== msg.queue?.longest || before.tab !== msg.tab ||
            before.subgroup !== msg.subgroup || before.company !== msg.company) showQueue();
        if (receipt !== msg.receipt?.seq) {
          receipt = msg.receipt?.seq;
          flash(receipt == null ? null : describe(msg.receipt));
          if (playing() && REFUSED.has(msg.receipt?.phase)) send({ type:'cue', name:'ui.reject' });
        }
        danger(playing() && msg.crisis);
      } else if (msg?.type === 'placement') placement = msg;
      else if (msg?.type === 'settings') reading.shortcuts = msg.shortcuts ?? {};
      else return;
      shortcuts();
      signal();
    },
    render(next) {
      if (state && state.tick > next.tick) { previous = null; flash(null); beat(null, {}); }
      state = next;
      setMark(seal,playing() && subjectMark(next));
      const crisis = playing() && reading.field.crisis;
      const key = [next.selection?.length,next.selection?.[0]?.entityId,next.selection?.at(-1)?.entityId].join('/');
      if (selectedKey !== key) {
        if (flashed && !flashed[2]) flash(null);
        showQueue();
      }
      selectedKey = key;
      const phase = beat(playing() && state, reading.field);
      if (previous && previous.id !== crisis?.id && playing() && !flashed?.[2]) {
        const squad = next.regiments?.find(r => r.id === previous.id);
        if (squad?.state === 'routing') flash([previous.name + ' 溃退', '仍可指定撤离方向', true]);
        else if (previous.withdrawing && ['idle', 'moving', 'braced', 'engaged'].includes(squad?.state)) {
          flash([previous.name + ' 已稳住', '可以重新接战']);
        }
      }
      previous = crisis;
      // A block can arrive a frame after the charge, and at high game speed
      // the next phase can precede the wall-clock expiry of the last cue.
      // Replace an old combat headline, not an unrelated order rejection.
      if (phase && !crisis && (!flashed || combat && (!flashed[2] || phase[2])) &&
          !placement?.building && !reading.field.target && !reading.field.guard && !reading.field.wildGuard &&
          reading.field.foe == null) flash(phase, true);
      danger(crisis);
      shortcuts();
      signal();
    },
  };
}
