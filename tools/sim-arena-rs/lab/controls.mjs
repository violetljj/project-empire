const asTime = tick => Math.floor(tick/1200)+':'+String(Math.floor(tick/20)%60).padStart(2,'0');
const fmt = n => n.toLocaleString('zh-CN');
const civs = {aegis_kingdom:'圣盾', steppe_khanate:'苍穹',xuanyao_dynasty:'玄曜',frostwolf_jarldom:'霜狼',
  solaris_dominion:'曦阳',crescent_sultanate:'新月',aurelian_empire:'紫宸',ironforge_guild:'赤铁'};
const ages = {dark:'Ⅰ',feudal:'Ⅱ',castle:'Ⅲ',imperial:'Ⅳ'};
const diff = {casual:'休闲',standard:'标准',hard:'困难',grandmaster:'宗师'};
const actions = {slaughter_herd:'宰畜',unpack_building:'迁营落地',attack_target:'指定攻击',guard:'护卫',trade:'启运',move:'移动',attack_move:'进攻移动',set_stance:'切换姿态',build:'建造',train:'训练'};
const route = name => name==='diplomacy'?'控地':'商贸';
const text = (id,value) => $(id).textContent=value;
const node = (parent,tag,value,css='') => {
  const n=document.createElement(tag);n.textContent=value;if(css)n.className=css;parent.append(n);return n;
};
const seat = (p,stats) => p?'P'+(p.playerId+1)+'　'+(civs[p.civId]||p.civId)+' '+(ages[stats.age]||stats.age):'';
const level = p => p.isAI?(diff[p.aiDifficulty]||p.aiDifficulty||'标准'):'手动';
const duration=t=>t%1200===0?t/1200+' 分钟':t/20+' 秒';
function label(e,log) {
  switch(e.type){
    case 'lead':return route(e.route)+((e.resumed??(e.left+1<log.field.goals?.[e.route]))?'恢复计时 · 余 ':'倒计时开始 · ')+duration(e.left+1);
    case 'break':return route(e.route)+'计时中断';
    case 'route':return e.count?'在运且有守备的线路：'+e.count:'商路未计分';
    case 'flag':return (e.seat<0?'争回中立 · ':'控制 · ')+log.field.flags[e.flag][0];
    case 'contact':return '首次受袭警报';
    case 'age':return '发展到阶段 '+(ages[e.age]||e.age);
    case 'loss':return '损失 · '+actorName(e.def);
    case 'built':return '建成 · '+actorName(e.def);
    case 'invalid_guard':return '护卫错误地指向建筑 · '+actorName(e.def);
    case 'reject':return '首条拒令 · '+e.reason;
    case 'crowd':return '同片 3×3 格 · '+e.count+' 个单位同时滞留';
    case 'motion':return actorName(e.def)+' #'+e.entity+' · 滞留 '+duration(e.duration)+(e.amount?'（携带 '+e.amount+'）':'');
    case 'foundation':return actorName(e.def)+' #'+e.entity+' · '+duration(e.duration)+'无进度';
    case 'reversal':return '往返改令 #'+e.entity+' · '+e.count+' 次';
    case 'hotspot':return '同格战损 · '+e.count+' 人';
    case 'repeated':return (actions[e.action]||e.action)+(e.def?' '+actorName(e.def):'')+(e.entity?' #'+e.entity:'')+' · 同令 '+e.count+' 次';
    case 'order':return (actions[e.action]||e.action)+(e.n?' × '+e.n:'');
    case 'cost':return e.stage+' 峰值 · '+(e.ns/1e6).toFixed(2)+' ms';
    case 'diverge':return '首个不同校验点 #'+e.checkpoint;
    case 'tail':return '复盘未决局 · 最后 5 分钟';
    case 'end':return e.name;
  }
}
function runReport(report) {
  const map=board(), {rows,logs,timing:t}=report;
  let index=0,row,log,events=[],tick=0,playing=false,last=0,anim,active=-1,marked=[],frame;
  const stamp=$('stamp');
  stamp.replaceChildren();
  node(stamp,'b',rows.length+' 局');
  node(stamp,'span',fmt(rows.reduce((s,r)=>s+r.ticks,0))+' tick');
  if(report.fixed)node(stamp,'span','固定指令','gold');
  if(report.verified)node(stamp,'span','✓ 回放一致','gold');
  if(report.repeated)node(stamp,'span','✓ 复跑一致','gold');
  node(stamp,'span','引擎 '+report.engine.slice(0,8),'wide');
  text('perf','排队及调度 '+fmt(t.queueMs)+' ms　构建 '+fmt(t.buildMs)+' ms　对局与校验 '+fmt(t.simMs)+' ms　'+t.workers+' 线程');
  const tabs=rows.map((r,i)=>{
    const tab=node($('cases'),'button','');
    const label=report.mode==='ford'||report.mode==='custom'?r.title:
      ((r.duel?.map==='twin_river_crossings'?'双河':r.duel?.map==='blackwood_pass'?'黑林':r.duel?.map)+' · '+r.title);
    node(tab,'span',label.replaceAll(' · ',' ·\u2009'));node(tab,'small',asTime(r.ticks)+'　'+r.outcome);
    tab.title=r.id;tab.onclick=()=>select(i);return tab;
  });
  const sheet=$('overview');
  $('close-overview').onclick=()=>sheet.close();
  $('open-overview').onclick=()=>{stop();sheet.showModal();};
  const series=report.series;
  if(series) {
    const names=series.civs.map((c,i)=>(civs[c]||c)+' · '+(diff[series.levels[i]]||series.levels[i])+' '+series.wins[i]+' 胜');
    text('scoreboard',names.join('　/　')+'　　 出生位胜场 '+series.seatWins.join(' : ')+'　·　'+
      series.pairs+' 对换边 · '+series.pending+' 未决 · '+series.draws+' 平局');
  } else text('scoreboard',rows.length+' 种操作 · '+logs[0].field.name);
  const vs=rows.some(r=>r.comparison);
  const head=node($('columns'),'tr','');
  for(const label of ['局名','P1 / P2','终局','用时',...(vs?['基线','首个不同点']:[]),
    '首次受袭/损失','损失','护卫错令','滞留','停工','同令组','往返组','战损点']){
    const cell=node(head,'th',label);
    if(label==='首次受袭/损失')cell.title='首次受袭警报或实体损失';
  }
  for(const [i,r] of rows.entries()) {
    const tr=node($('matches'),'tr',''),td=node(tr,'td','');
    const button=node(td,'button',tabs[i].firstChild.textContent);
    button.onclick=()=>{sheet.close();select(i);tabs[i].scrollIntoView({block:'nearest',inline:'nearest'});};
    const count=key=>Object.values(r.alerts?.counts??{}).reduce((n,s)=>n+(s[key]??0),0);
    node(tr,'td',r.players.map(p=>civs[p.civId]??p.civId).join(' / '));
    node(tr,'td',r.outcome);
    node(tr,'td',asTime(r.ticks));
    if(vs) {
      node(tr,'td',r.comparison?.outcome??'—');
      node(tr,'td',r.comparison?.divergedAt??(r.comparison?.same?'一致':'—'));
    }
    const before=r.comparison;
    const change=(prev,value,show=n=>n)=>prev!==undefined && prev!==value ? show(prev)+' → '+show(value) : show(value);
    node(tr,'td',change(before?.firstContact,r.firstContact,v=>v!=null?asTime(v):'—'));
    node(tr,'td',change(before?.losses,r.losses));
    node(tr,'td',change(before?.invalid,r.invalid),r.invalid?'p2':'');
    for(const k of ['motion','foundation','repeated','reversal','hotspot']) {
      const n=count(k);
      const prev=before?.observations;
      const sig=(k==='hotspot'||k==='reversal') && before?.reversals==null ? undefined : prev;
      const cell=node(tr,'td',change(sig ? sig[k]??0 : undefined,n),n?'gold':'soft');
      if(n) {
        cell.title=({reversal:'0.8 秒内 A→B→A 至少两次的组数',hotspot:'同一格损失至少 6 名武装单位的位置数',repeated:'完全相同且至少出现 8 次的指令组数',
          foundation:'采样连续 60 秒没有施工进展的地基数', motion:'移动或返程时采样 20 秒未前进半格的单位数。点击优先定位同时滞留最多的 3×3 格'})[k];
        cell.style.cursor='pointer';
        cell.onclick=()=>{button.click();$('filter').value='suspects';list();
          const peak=k==='motion' ? events.filter(e=>e.type==='crowd').sort((a,b)=>b.count-a.count)[0] : null;
          const e=peak??events.find(e=>e.type===k);if(e){seek(e.tick);map.focus(e);}
        };
      }
    }
  }
  function select(i) {
    stop();
    index=i;row=rows[i];log=logs[i];frame=null;active=-1;
    tabs.forEach((tab,j)=>tab.classList.toggle('active',j===i));
    text('title',log.field.name);
    text('meta','种子 '+row.seed+'　·　'+row.players.map(level).join(' / ')+'　·　'+row.ticks+' tick');
    text('duration',asTime(row.ticks));
    text('summary',row.outcome+'　'+asTime(row.ticks)+'　·　'+row.changes+' 次计时中断');
    text('diag',row.diagnosis.join('；')||('记录 '+row.losses+' 次损失 · '+row.events.filter(e=>e.type==='flag').length+' 次易手'));
    $('diag').title=(row.profile?.stages??[]).slice(0,6).map(p=>p.stage+' '+p.percent+'%').join(' · ');
    const cp=row.comparison;
    text('compare',!cp?'':('基线 '+cp.outcome+' '+asTime(cp.ticks)+'　·　'+
      (cp.divergedAt!=null?'首个不同校验点 '+cp.divergedAt:cp.same?'终局一致':'终局不同')+
      (cp.invalid!==row.invalid?'　无效护卫 '+cp.invalid+' → '+row.invalid:'')));
    text('checksum','终局 '+row.hash+(row.verification?'　·　'+row.verification.checkpointCount+' 个回放校验点':'　·　未单独回放'));
    $('slider').max=row.ticks;
    $('filter').value='major'; map.select(row,log);list();
    const first=log.events.find(e=>e.type==='contact'||e.type==='lead');
    const clash=log.events.find(e=>e.type==='contact');
    seek(Math.min(row.ticks,(clash?.tick??first?.tick??Math.floor(row.ticks/2))+60));
    $('jump').hidden=!copyText();
  }
  function list() {
    const list=$('events'),pins=$('pins');list.replaceChildren();pins.replaceChildren();
    const set=$('filter').value;
    const extra=row.tape.flatMap(b=>b.commands.filter(()=>b.tick<row.ticks).map(c=>({
      tick:b.tick,type:'order',seat:c.playerId,action:c.type,n:c.entityIds?.length,x:c.target?.x,y:c.target?.y
    })));
    const alerts=row.alerts?.samples??[];
    const badge=$('filter').querySelector('option[value="suspects"]');
    badge.textContent='待排查'+(alerts.length?' · '+alerts.length:'');
    if(set==='suspects'||set==='all')extra.push(...alerts);
    if(set==='major')extra.push(...alerts.filter(e=>e.type==='crowd'));
    const stage=$('filter').querySelector('option[value="cost"]');
    stage.hidden=!row.profile;stage.disabled=!row.profile;
    if(set==='cost')for(const p of row.profile?.stages??[])extra.push({type:'cost',tick:p.worstTick,stage:p.stage,ns:p.worstNs});
    const flag=row.comparison?.divergedAt;
    // The checkpoint for step N refers to the resulting world at tick N+1.
    if(flag!=null) extra.push({tick:Math.min(flag+1,row.ticks),type:'diverge',checkpoint:flag});
    if(row.tail) extra.push({tick:row.tail.since,type:'tail'});
    extra.push({tick:row.ticks,type:'end',name:row.outcome});
    const changed=log.events.filter(e=>e.tick!==0||e.type!=='flag');
    let lastRoute=-1e6;
    events=[...changed,...extra].sort((a,b)=>a.tick-b.tick).filter(e=>{
      if(set==='major') {
        // Keep the first route fluctuation in a queue burst; clocks themselves
        // are never coalesced. The All filter retains every sample.
        if(e.type==='route'){const gap=e.tick-lastRoute;lastRoute=e.tick;return gap>=20;}
        return !['loss','built','reject','invalid_guard'].includes(e.type);
      }
      if(set==='suspects')return alerts.includes(e);
      if(set==='errors')return ['invalid_guard','reject'].includes(e.type);
      return set==='all'||e.type===set;
    });
    active=-1;
    marked=events.map(e=>{
      const item=node(list,'button',''), copy=label(e,log);
      const title=asTime(e.tick)+'　'+copy+'  · tick '+e.tick;
      item.title=title+(e.since!=null?' · 每秒采样，自 '+asTime(e.since)+' 未见明显进展':e.last?' · 末次 '+asTime(e.last):'');
      node(item,'time',asTime(e.tick));
      const team=node(item,'span',e.seat>=0?'P'+(e.seat+1):'—');
      team.style.color=tint(e.seat);
      node(item,'span',copy,'text');node(item,'span','#'+e.tick,'tick');
      item.onclick=()=>{stop();seek(e.tick);map.focus(e);};
      if(events.length<220||['lead','break','flag','diverge'].includes(e.type)){
        const pin=node(pins,'button','','p'+(e.seat+1));
        pin.style.left=(100*e.tick/Math.max(1,row.ticks))+'%';
        if(e.type==='lead'||e.type==='break')pin.style.height='19px';
        pin.title=title;pin.setAttribute('aria-label',title);pin.onclick=item.onclick;
      }
      return item;
    });
    if(!events.length)node(list,'small','本局没有这类记录');
    syncList(true);
  }
  function syncList(scroll) {
    const i=events.findLastIndex(e=>e.tick<=tick);
    if(i!==active) {
      marked[active]?.classList.remove('current');active=i;
      const m=marked[i];m?.classList.add('current');
      if(m && scroll) {
        const box=$('events');
        box.scrollTop+=m.getBoundingClientRect().top-box.getBoundingClientRect().top-box.clientHeight*.38;
      }
    }
    $('prev').disabled=events.every(e=>e.tick>=tick);
    $('next').disabled=events.every(e=>e.tick<=tick);
  }
  function bars(stats) {
    const paired=stats.length===4 && row.players.length===4 &&
      row.players[0].team===row.players[1].team && row.players[2].team===row.players[3].team &&
      row.players[0].team!==row.players[2].team;
    const sides=paired?[stats.slice(0,2),stats.slice(2)]:[[stats[0]],[stats[1]||{}]];
    const labelSide=side=>side.map(s=>seat(row.players.find(p=>p.playerId===s.seat),s)).join(' · ');
    const statsBox=$('stats');statsBox.replaceChildren();
    text('one',labelSide(sides[0]));
    text('two',labelSide(sides[1]));
    const pct = s => s.control==null?'-':(s.control/1000).toFixed(1);
    const g = log.field.goals;
    for(const [label,k,format,max] of [
      ['人口','population',s=>s.cap==null?'-':s.population+' / '+s.cap],
      ['劳工 / 闲置','workers',s=>s.workers==null?'-':s.workers+' / '+s.idle],
      ['有武装单位','army',s=>s.army??'-'],
      ['库存总额','wealth',s=>s.wealth!=null?fmt(s.wealth):'-',g?.wealth],
      ['有效控制区','control',pct,log.field.flags.length*1000],
      ['护商线路','guarded',s=>s.guarded??'-',g?.guarded],
    ]){
      if(stats.every(s=>s[k]==null))continue;
      const denom=Math.max(...stats.map(s=>s[k]||0),max||0,1);
      for(const [i,side] of sides.entries()){
        if(i)node(statsBox,'div',label);
        const span=node(statsBox,'span','');
        for (const data of side) {
          const cell=paired?node(span,'div',''):span;
          cell.textContent=(paired?'P'+(data.seat+1)+' · ':'')+format(data);
          if(k==='wealth'&&data.stores)cell.title='粮 / 木 / 金 / 石：'+['food','wood','gold','stone'].map(k=>data.stores[k]).join(' / ');
          const meter=node(cell,'div','','meter');
          const bar=node(meter,'i','');bar.style.width=(100*(data[k]||0)/denom)+'%';
          if(paired)bar.style.background=tint(data.seat);
        }
      }
    }
    text('fight','双方采样');
  }
  function seek(v,scroll=true) {
    tick=Math.min(row.ticks,Math.max(0,Math.round(v)));
    $('slider').value=tick;text('clock',asTime(tick));text('tick','tick '+fmt(tick));
    const sample=log.frames.findLast(f=>f.tick<=tick)??log.frames[0];
    if(frame!==sample){frame=sample;bars(frame.stats);text('sample','位置采样 #'+frame.tick);}
    map.paint(tick,sample);syncList(scroll);
  }
  function move(dir) {
    stop();const e=dir>0?events.find(e=>e.tick>tick):events.findLast(e=>e.tick<tick);
    if(e)seek(e.tick);
  }
  function stop(){playing=false;cancelAnimationFrame(anim);text('play','播放');}
  function loop(now) {
    if(!playing)return;
    const speed=parseInt($('speed').value,10);
    const delta=Math.floor((now-last)*.02*speed);
    if(delta>0){
      last+=delta/(.02*speed);seek(tick+delta);
      if(tick===row.ticks)return stop();
    }
    anim=requestAnimationFrame(loop);
  }
  $('play').onclick=()=>{
    if(playing)return stop();
    if(tick===row.ticks)seek(0);
    playing=true;text('play','暂停');last=performance.now();anim=requestAnimationFrame(loop);
  };
  $('slider').oninput=e=>{stop();seek(+e.target.value);};
  $('filter').onchange=list;
  $('prev').onclick=()=>move(-1);$('next').onclick=()=>move(1);
  window.addEventListener('keydown',e=>{
    if(e.target.matches('button, input, select'))return;
    if(e.code==='Space'){$('play').click();e.preventDefault();}
    if(e.key==='ArrowRight'||e.key==='ArrowLeft'){move(e.key==='ArrowRight'?1:-1);e.preventDefault();}
  });
  function copyText(){
    if(!row.bundled||report.fixed||report.mode==='custom'||!/^[a-z0-9_-]+$/.test(row.id))return '';
    const d=row.duel;
    let cmd='pnpm sim:lab '+report.mode+' --case '+row.id+' --at '+tick+' --opening '+row.opening;
    if(d){
      const seats=a=>row.id.endsWith('-b')?[...a].reverse():a;
      cmd+=' --map '+d.map+' --seed '+d.seed+' --civs '+seats(d.civs).join(',')+' --levels '+seats(d.levels).join(',');
    }
    const center=map.center();
    if(center)cmd+=' --focus '+center.map(n=>Math.max(0,n).toFixed(1)).join(',')+' --zoom 16';
    return /^[\w :,.+-]+$/.test(cmd)?cmd:'';
  }
  $('jump').onclick=async()=>{
    const cmd=copyText();if(!cmd)return;
    try{
      await navigator.clipboard.writeText(cmd);text('jump','已复制 · 当前代码重算');
      setTimeout(()=>text('jump','复制实机定位命令'),1900);
    }catch{window.prompt('复制到项目终端，以当前代码重算',cmd);}
  };
  // The fragment points into this local report, not into the simulation.
  // Latest.html rolls over. Never display a new match as an old bookmark.
  $('clock').onclick=async()=>{
    stop();
    const url=new URL(location.href);
    url.hash=new URLSearchParams({case:row.id,tick,hash:row.hash,view:map.view(),filter:$('filter').value});
    try{
      await navigator.clipboard.writeText(url.href);
      text('clock','已复制');setTimeout(()=>text('clock',asTime(tick)),1300);
    }catch{window.prompt('复制这一刻的本地战报链接',url.href);}
  };
  function openMoment() {
    const params=new URLSearchParams(location.hash.slice(1));
    const i=rows.findIndex(r=>r.id===params.get('case')&&String(r.hash)===params.get('hash'));
    const t=params.get('tick');
    if(i<0||!/^\d+$/.test(t)||+t>rows[i].ticks){
      select(Math.max(0,rows.findIndex(r=>r.id==='dual')));
      if(params.has('case'))text('compare','旧定位与本份战报不符 · 已打开默认对局');
      return;
    }
    select(i);
    tabs[i].scrollIntoView({block:'nearest',inline:'nearest'});
    const filter=$('filter');
    if([...filter.options].some(o=>!o.disabled&&o.value===params.get('filter'))){
      filter.value=params.get('filter');list();
    }
    seek(+t);
    if(params.has('view'))map.restore(params.get('view'));
  }
  window.addEventListener('hashchange',openMoment);
  openMoment();
}
try{
  const bytes=Uint8Array.from(atob($('report').textContent.trim()),ch=>ch.charCodeAt(0));
  const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  runReport(await new Response(stream).json());
}catch(e){text('stamp','战报读取失败：'+e.message);throw e;}
