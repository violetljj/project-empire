// A map briefing, not intelligence. Use only the public skeleton's two
// broad flanks, never the seed, generated region geometry or army positions.
export function searchSectors(map, known) {
  if (!map?.regionIds?.includes('back_meadow-0')) return [];
  return ['左翼牧场', '右翼牧场'].flatMap((label, i) => {
    const id = 'back_meadow-' + i;
    if (!map.regionIds.includes(id) || known.some(g => g.id === id)) return [];
    return [{ id, label, x: map.w * (i ? .9 : .1), y: map.h * (i ? .45 : .55) }];
  });
}

export function discovery(previous, next) {
  if (!previous.length) return '';
  const fresh = next.filter(g => g.capture && !previous.some(r => r.id === g.id));
  if (fresh.length > 1) return '探明 ' + fresh.length + ' 处旗位 · 查看霸业';
  const flag = fresh[0];
  if (!flag) return '';
  const action = flag.capture.contested ? '交战中' : flag.controllerPlayerId == null
    ? '无主，驻兵夺旗' : '已有归属';
  return '探明 ' + flag.name + ' · ' + action;
}

export function createCompass(canvas, redraw, ink) {
  const caption = document.createElement('div');
  caption.className = 'field-dispatch';
  caption.hidden = true;
  canvas.closest('#minimap-panel').append(caption);
  let scouts = [], losses = [], total = 0, report = '', timer, playing = false;
  function refresh() {
    const toll = total ? '我方折损 × ' + total : '';
    caption.textContent = [toll, report].filter(Boolean).join('　');
    caption.hidden = !caption.textContent;
    caption.toggleAttribute('data-casualty', !!toll);
    clearTimeout(timer);
    if (!caption.hidden) timer = setTimeout(resetDispatch, 4200);
  }
  function resetDispatch() {
    const repaint = losses.length > 0;
    losses = [];
    total = 0;
    report = '';
    refresh();
    if (repaint) redraw();
  }
  return {
    reset() {
      scouts = [];
      playing = false;
      resetDispatch();
    },
    sectors: () => scouts,
    sync(map, old, pins, state) {
      const live = !!state && !(state.observing || state.review || state.outcome || state.defeated || state.matchEnded);
      const enabled = live && !state.trial && state.hegemonyProgress?.diplomacy?.totalRegions;
      const next = enabled ? searchSectors(map, pins) : [];
      const changed = scouts.length !== next.length || scouts.some((s,i) => s.id !== next[i].id);
      scouts = next;
      if (playing && !live) resetDispatch();
      const found = playing && enabled && discovery(old, pins);
      playing = live;
      if (found && !total) { report = found; refresh(); }
      return changed;
    },
    casualties(fallen, seat) {
      if (!playing || !fallen || fallen.seat !== seat || !fallen.at.length) return false;
      total += fallen.at.length;
      losses = losses.concat(fallen.at).slice(-24);
      report = '';
      refresh();
      return true;
    },
    plot(ctx, scale) {
      for (const {x,y} of scouts) {
        ctx.save();
        ctx.translate(x*scale, y*scale);
        ctx.rotate(-Math.PI/4);
        ctx.scale(1, 5/3);
        ctx.beginPath();
        ctx.arc(0, 0, 8, 0, Math.PI*2);
        ctx.fillStyle = ink('night', .92);
        ctx.fill();
        ctx.strokeStyle = ink('gold');
        ctx.setLineDash([3,2]);
        ctx.lineWidth = 1.5;
        ctx.stroke();
        ctx.fillStyle = ink('ink');
        ctx.font = 'bold 13px Georgia';
        ctx.textAlign = 'center';
        ctx.fillText('?', 0, 4.5);
        ctx.restore();
      }
      if (!losses.length) return;
      ctx.save();
      ctx.beginPath();
      for (const [u,v] of losses) {
        const x = u * scale / 10, y = v * scale / 10;
        ctx.moveTo(x-5,y); ctx.lineTo(x+5,y);
        ctx.moveTo(x,y-5); ctx.lineTo(x,y+5);
      }
      ctx.lineWidth = 4; ctx.strokeStyle = ink('night'); ctx.stroke();
      ctx.lineWidth = 2; ctx.strokeStyle = '#ff8771'; ctx.stroke();
      ctx.restore();
    },
  };
}
