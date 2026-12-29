// The chart supplies the corners of the orthographic ground plane in tenths
// of tiles. Draw only the selected levy's own home radius. This is a guide,
// never a test of damage, reachability, or the soldier's current position.
export function levyRing(state,site) {
  const rule=state?.civMechanics?.district;
  if (!rule || state.observing || state.matchEnded || state.defeated) return;
  if (site?.building) {
    if (site.issue || !site.point || !rule.buildingDefIds.includes(site.building)) return;
    return [...site.point,rule.radiusTiles];
  }
  if (!state.selection?.length || !state.mechanics?.districts?.length) return;
  const items=state.selection.filter(s=>s.ownerId===state.playerId);
  if (!items.length) return;
  const ids=new Set(items.map(s=>s.entityId));
  const districts=state.mechanics.districts.filter(d=>ids.has(d.entityId)||d.entityIds.some(id=>ids.has(id)));
  if (districts.length!==1) return;
  const d=districts[0], point=state.places?.[d.entityId];
  if (point) return [...point,d.radiusTiles];
}

export function ringMatrix(view,ring) {
  if (!ring || view?.length!==8) return;
  const [x,y,r]=ring;
  const [ox,oy,tx,ty,,,bx,by]=view;
  const ux=tx-ox, uy=ty-oy, vx=bx-ox, vy=by-oy;
  const det=ux*vy-uy*vx;
  if (Math.abs(det)<1 || !(r>0)) return;
  const px=x*10-ox, py=y*10-oy;
  const matrix=[10*r*vy,-10*r*uy,-10*r*vx,10*r*ux,px*vy-py*vx,py*ux-px*uy]
    .map(n=>n/det);
  if (matrix.every(Number.isFinite)) return matrix;
}

export function districtGuide(host) {
  let view,ring,svg,signature;
  function update() {
    if (!ring && !svg) return;
    const m=ringMatrix(view,ring);
    if (!m) {
      svg?.remove();
      svg=signature=undefined;
      return;
    }
    const key=m.join(' ');
    if (key===signature) return;
    signature=key;
    if (!svg) {
      svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
      svg.setAttribute('viewBox','0 0 1 1');
      svg.setAttribute('preserveAspectRatio','none');
      svg.setAttribute('aria-hidden','true');
      svg.id='district-reach';
      svg.innerHTML='<g fill="none" stroke="#ffdd95">'+
        '<circle r="1" stroke="#07192a" stroke-opacity=".55" stroke-width="3" vector-effect="non-scaling-stroke"/>'+
        '<circle r="1" stroke-width="1.5" stroke-dasharray="8 6" vector-effect="non-scaling-stroke"/>'+
        '<path d="M-.055 -.986L0 -.925L.055 -.986M-.055 .986L0 .925L.055 .986M-.986 -.055L-.925 0L-.986 .055M.986 -.055L.925 0L.986 .055" vector-effect="non-scaling-stroke" stroke-width="2"/></g>';
      host.prepend(svg);
    }
    svg.firstElementChild.setAttribute('transform','matrix('+key+')');
  }
  return {
    camera(corners) { view=corners; update(); },
    select(state,site) { ring=levyRing(state,site); update(); },
  };
}
