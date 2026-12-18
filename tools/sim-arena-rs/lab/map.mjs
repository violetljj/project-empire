// Presentation runs in a stand-alone HTML report, never inside the game.
const $ = id => document.getElementById(id);
const hues = ['#98d9ff','#ff9b76','#88dcc0','#f1c065','#c2aeff','#ffa6c4','#c7df7e','#d9dcea'];
const tint = seat => hues[seat] || '#f4d084';
const actors = { archer:'弓手', spearman:'枪兵', knight:'骑士', villager:'村民', town_center:'镇厅',
  scout_cavalry:'斥候', trade_cart:'商车', house:'民居', granary:'粮仓', market:'市场',
  farm:'农田', neutral_market:'中立商站', stable:'马厩', barracks:'兵营', mill:'磨坊',
  militia:'民兵', halberdier:'戟兵',petard:'爆破兵',steppe_pasture:'牧场',ovoo_pasture:'骑营',steppe_herd_horse:'马',steppe_herd_sheep:'羊',
  outpost:'前哨', lumber_camp:'伐木营', mining_camp:'采矿营', blacksmith:'铁匠铺' };
const actorName = id => actors[id] || id;
const terrain = ['#354e44','#3c5646','#665738','#777050','#4f534d','#35636d','#254958','#849599'];

function board() {
  const canvas = $('field'), ctx = canvas.getContext('2d'), ground = document.createElement('canvas');
  let width, height, state, scale, x0, y0, zoom = 1, point = null, drag, showNames = true;
  const at = (x,y) => [x0 + scale*x, y0 + scale*y];
  const loc = (x,y) => [(x-x0)/scale,(y-y0)/scale];
  function transform() {
    const f = state.log.field;
    scale = Math.min((width - 32) / f.width, (height - 27) / f.height) * zoom;
    const axis = (length, n, pos) => n*scale <= length - 8 ? (length - scale*n)/2 :
      Math.min(12,Math.max(length - scale*n - 12,length/2 - pos*scale));
    x0 = axis(width, f.width, point[0]); y0 = axis(height,f.height,point[1]);
  }
  function select(data,log) {
    state = {data,log,frame:log.frames[0],tick:0};
    const f = log.field;
    ground.width = f.width * 3; ground.height = f.height * 3;
    const g = ground.getContext('2d');
    for(let i=0; i<f.terrain.length; ++i) {
      const x = i % f.width, y = Math.floor(i/f.width);
      g.fillStyle = terrain[+f.terrain[i]] || terrain[0];
      g.fillRect(x*3,y*3,3,3);
      g.fillStyle = 'rgba(185,195,134,' + ((i*31051 % 47)/950) + ')';
      g.fillRect(x*3,y*3,3,3);
    }
    for (const [x,y,kind] of f.resources||[]) {
      const tree=kind==='wood';
      g.fillStyle=({wood:'#223a33',stone:'#858681',gold:'#e6b867',food:'#956958'})[kind]||'#51534a';
      if(tree){
        g.beginPath();g.arc(x*.75,y*.75,2.65,0,2*Math.PI);g.fill();
        g.fillStyle='#486043';g.beginPath();g.arc(x*.75-.6,y*.75-.7,1.5,0,2*Math.PI);g.fill();
      } else g.fillRect(x*.75-2,y*.75-2,4,4);
    }
    for(const b of f.bridges||[]) {
      const dx=b.endTileX-b.startTileX,dy=b.endTileY-b.startTileY;
      const l=Math.hypot(dx,dy)*3,w=3*b.widthTiles;
      g.save();g.translate((b.startTileX+.5)*3,(b.startTileY+.5)*3);g.rotate(Math.atan2(dy,dx));
      g.fillStyle='#94826a';g.fillRect(-1,-w/2,l+2,w);
      g.strokeStyle='#d2bb8a';g.strokeRect(-1,-w/2,l+2,w);g.restore();
    }
    $('info').textContent = '';
    if (f.id === 'hearthford_convoy') { zoom = 1.48; point = [40,59]; }
    else { zoom = 1; point = [f.width / 2, f.height / 2]; }
    resize();
  }
  function resize() {
    if (!state) return;
    const ratio = Math.min(2,window.devicePixelRatio || 1);
    width = canvas.clientWidth; height = canvas.clientHeight;
    canvas.width = Math.round(width*ratio); canvas.height = Math.round(height*ratio);
    ctx.setTransform(ratio,0,0,ratio,0,0);
    draw();
  }
  function actor(id) {
    const {log,frame}=state;
    return log.changes?.[id]?.findLast(([t])=>t<=frame.tick)?.[1] ?? log.actors[id];
  }
  function paint(tick,frame) {
    if (!state) return;
    state.frame=frame; state.tick=tick; draw();
  }
  function flag(x,y,label,owner,used,index) {
    const color = tint(owner);
    ctx.strokeStyle='#14212a'; ctx.fillStyle=color; ctx.lineWidth=2;
    ctx.beginPath(); ctx.moveTo(x,y-8); ctx.lineTo(x+7,y); ctx.lineTo(x,y+8); ctx.lineTo(x-7,y);ctx.closePath();
    ctx.fill();ctx.stroke();ctx.fillStyle='#18222a';ctx.fillRect(x-2,y-2,4,4);
    if (!showNames) return;
    ctx.font='600 12px "Microsoft YaHei UI",sans-serif';
    const w=ctx.measureText(label).width+14, h=21;
    const dx=index%2===0 ? 1:-1;
    let pos;
    for (const [side,dy] of [[dx,-27],[-dx,-27],[dx,6],[-dx,6],[dx,-49],[-dx,29],[dx,29]]) {
      const left=x+(side===1?12:-12-w), top=y+dy;
      if (left<1 || left+w>width-1 || top<2 || top+h>height-1) continue;
      if (!used.some(([u,v,r])=>u<left+w+4 && left<u+r+4 && v<top+h+3 && top<v+h+3)) {
        pos=[left,top,w];break;
      }
    }
    if (!pos) return;
    used.push(pos);
    const [left,top] = pos;
    ctx.strokeStyle=color;ctx.lineWidth=1;
    ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(left+w/2,top+10);ctx.stroke();
    ctx.fillStyle='#101922ef';ctx.fillRect(left,top,w,h);ctx.fillStyle=color;
    ctx.fillText(label,left+7,top+15);
  }
  function draw() {
    const {log,frame,tick} = state, f = log.field;
    transform();
    ctx.fillStyle='#121c23';ctx.fillRect(0,0,width,height);
    ctx.drawImage(ground,x0,y0,scale*f.width,scale*f.height);
    ctx.save();ctx.beginPath();ctx.rect(x0,y0,scale*f.width,scale*f.height);ctx.clip();
    ctx.lineWidth=0.6;ctx.strokeStyle='#ffe8af20';ctx.beginPath();
    for(let x=0;x<=f.width;x+=8){ctx.moveTo(x0+x*scale,y0);ctx.lineTo(x0+x*scale,y0+scale*f.height);}
    for(let y=0;y<=f.height;y+=8){ctx.moveTo(x0,y0+y*scale);ctx.lineTo(x0+scale*f.width,y0+y*scale);}
    ctx.stroke();
    const owners=[];
    for (const e of log.events) {
      if (e.tick>tick) break;
      if(e.type==='flag') owners[e.flag]=e.seat;
      if(e.type==='loss' && tick-e.tick<130){
        const [x,y]=at(e.x/1000,e.y/1000);
        ctx.strokeStyle='#ffce8ac9';ctx.lineWidth=1.2;ctx.beginPath();
        ctx.moveTo(x-3,y-3);ctx.lineTo(x+3,y+3);ctx.moveTo(x-3,y+3);ctx.lineTo(x+3,y-3);ctx.stroke();
      }
    }
    f.flags.forEach(([,x,y],i)=>{
      const [cx,cy]=at(x+.5,y+.5);
      ctx.beginPath(); ctx.arc(cx,cy,Math.max(10,scale*2.2),0,2*Math.PI);
      ctx.fillStyle=tint(owners[i])+'2a';ctx.fill();
      ctx.strokeStyle=tint(owners[i])+'85';ctx.lineWidth=1;ctx.stroke();
    });
    // Buildings are below units irrespective of spawn order.
    for(const buildings of [true,false]) for(const [id,a,b,action] of frame.pieces) {
      const [seat,def,role]=actor(id);
      if ((role===0)!==buildings) continue;
      const [x,y]=at(a/4,b/4);
      const r=Math.max(2,Math.min(5,scale*.43));
      const color=tint(seat);
      ctx.strokeStyle='#0b1b24';ctx.fillStyle=color;ctx.lineWidth=1.1;
      if(role===0) {
        const size=(def==='town_center'?1.6:1)*r*2.6;
        ctx.fillStyle=color+'60';ctx.strokeStyle=color+'aa';ctx.lineWidth=1;
        ctx.fillRect(x-size/2,y-size/2,size,size);ctx.strokeRect(x-size/2,y-size/2,size,size);
        continue;
      }
      ctx.beginPath();
      if(role===3){
        const sign=seat===1?-1:1;
        ctx.moveTo(x,y+sign*r*1.3);ctx.lineTo(x-r,y-sign*r);ctx.lineTo(x+r,y-sign*r);
      } else if(role===2){
        ctx.moveTo(x,y-r*1.7);ctx.lineTo(x+r*1.4,y);ctx.lineTo(x,y+r*1.7);ctx.lineTo(x-r*1.4,y);
        ctx.lineWidth=1.5;ctx.strokeStyle='#ffdf8b';
      } else ctx.arc(x,y,r*.85,0,2*Math.PI);
      ctx.closePath();ctx.fill();ctx.stroke();
      if(action===1){
        ctx.beginPath();ctx.arc(x,y,r+1.8,0,Math.PI*2);ctx.strokeStyle='#ffdd87';ctx.stroke();
      }
    }
    ctx.restore();
    const used=[];
    f.flags.forEach(([name,x,y],i)=>{
      const [cx,cy]=at(x+.5,y+.5);
      if(cx>0 && cx<width && cy>0 && cy<height)flag(cx,cy,name,owners[i],used,i);
    });
  }
  function zoomTo(k,x=width/2,y=height/2) {
    const [a,b]=loc(x,y);
    zoom=Math.max(1,Math.min(9,k));transform();
    point=[a-(x-width/2)/scale,b-(y-height/2)/scale];draw();
  }
  function focus(e) {
    const f=state.log.field;
    if(!e) e=state.log.events.find(ev=>ev.type==='contact'||ev.type==='loss');
    if(!e) return zoomTo(1);
    if(e.flag!=null) point=f.flags[e.flag].slice(1);
    else if(e.x!=null) point=[e.x/1000,e.y/1000];
    else if(e.entity!=null) {
      const unit=state.frame.pieces.find(([id])=>id===e.entity);
      if(!unit) return;
      point=[unit[1]/4,unit[2]/4];
    } else return;
    zoom=Math.max(zoom,2.5);draw();
  }
  $('in').onclick=()=>zoomTo(zoom*1.4);$('out').onclick=()=>zoomTo(zoom/1.4);
  $('fit').onclick=()=>zoomTo(1);$('focus').onclick=()=>focus();
  $('flags').onclick=()=>{$('flags').classList.toggle('on',showNames=!showNames);draw();};
  canvas.onwheel=e=>{e.preventDefault();zoomTo(zoom*(e.deltaY>0?.85:1.18),e.offsetX,e.offsetY);};
  canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.offsetX,e.offsetY];};
  canvas.onlostpointercapture=()=>{drag=null;};
  canvas.onpointerleave=()=>{$('info').textContent='';};
  canvas.onpointermove=e=>{
    const px=e.offsetX,py=e.offsetY;
    if(drag) {
      point=loc(width/2+drag[0]-px,height/2+drag[1]-py);drag=[px,py];draw();
    }
    const [a,b]=loc(px,py);
    let nearest, radius=10;
    for(const [id,x,y] of state.frame.pieces) {
      const dist=Math.hypot(x/4-a,y/4-b)*scale;
      if(dist<radius){nearest=id;radius=dist;}
    }
    const [seat,def]=actor(nearest)||[];
    $('info').textContent=Math.floor(a)+', '+Math.floor(b)+(nearest!=null?
      '　'+(seat<0?'中立':'P'+(seat+1))+' '+actorName(def)+' #'+nearest:'');
  };
  new ResizeObserver(resize).observe(canvas);
  function restore(view) {
    const [x,y,z]=view.split(',').map(Number);
    if(![x,y,z].every(Number.isFinite)||z<1||z>9)return;
    point=[x,y];zoom=z;draw();
  }
  return { select,paint,focus, center:()=>zoom>1?point:null,
    view:()=>[...point,zoom].map(n=>+n.toFixed(3)).join(','),restore };
}
