const {chromium}=require('playwright')
const root=require('node:path').resolve(process.argv[2])+'/'
const fs=require('fs')
async function draw({kind}){
const c=document.createElement('canvas'),ctx=c.getContext('2d');
const w=c.width=2600,h=c.height={Company:1720,Hands:1940,Views:2390,Stud:1840,Profile:1940}[kind]
const ink='#172d4d',gold='#90602a',line='#b49c74'
const bg=ctx.createRadialGradient(w*.5,h*.48,130,w*.5,h*.46,w*.73)
bg.addColorStop(0,'#fffdf6');bg.addColorStop(1,'#eae4d6')
ctx.fillStyle=bg;ctx.fillRect(0,0,w,h)
function text(t,x,y,n,col=ink,font='SimSun',align='left'){
ctx.font=n+'px '+font;ctx.textAlign=align;ctx.fillStyle=col;ctx.fillText(t,x,y)
}
function rule(x,y,width){ctx.fillStyle=line;ctx.fillRect(x,y,width,1.5)}
function shield(x,y){
ctx.save();ctx.translate(x,y);ctx.scale(2,2)
ctx.fillStyle=ink;ctx.fill(new Path2D("M1 1h34v25Q35 33 18 43Q1 33 1 26Z"))
ctx.fillStyle='#f8e6b4';ctx.fill(new Path2D("M13 7h10l-2 8 9-2v10l-9-2 2 11H13l2-11-9 2V13l9 2Z"))
ctx.restore()}
const index={Company:['王国卫队','01   /   COMPANY'],Hands:['武器与握持','02   /   CONTACTS'],Views:['同模转面','03   /   ROTATION'],Stud:['战马与鞍具','04   /   COURSER'],Profile:['仪容与装备','05   /   DETAILS']}[kind]
shield(72,32);text('圣盾王国   ·   '+index[0],178,98,59)
text('AEGIS     /     FORM  II                  '+index[1],w-72,90,33,gold,'Georgia','right')
rule(72,145,w-144);rule(72,h-99,w-144)
text('BLENDER     /     CYCLES     •     3D',w-72,h-40,28,ink,'Georgia','right')
const note={Company:'同尺度定姿    /    V2 人体母模    ·    62 骨',Hands:'五处握持与一处脚镫    /    实渲局部',Views:'正面    /    侧面    /    背面    /    俯视斜角',Stud:'深骝色战马    /    裸马与全装对照',Profile:'头盔    /    衣甲    /    马具'}[kind]
text(note,72,h-40,29,ink,'Microsoft YaHei')
function shadow(x,y,r){
 ctx.save();ctx.translate(x,y);ctx.scale(1,.098);const g=ctx.createRadialGradient(0,0,3,0,0,r)
 g.addColorStop(0,'#44321d47');g.addColorStop(.64,'#65503217');g.addColorStop(1,'#50332000')
 ctx.fillStyle=g;ctx.fillRect(-r,-r,2*r,2*r);ctx.restore()
}
async function photo(key){
 const im=new Image();im.src=window.images[key];await im.decode();return im
}
async function fit(key,x,bottom,ppm,scale,shade=true){
 const im=await photo(key)
 const temp=document.createElement('canvas');temp.width=im.width;temp.height=im.height
 const t=temp.getContext('2d');t.drawImage(im,0,0)
 const pixels=t.getImageData(0,0,im.width,im.height).data
 let l=im.width,r=0,b=0,u=im.height
 for(let y=0;y<im.height;y++)for(let x=0;x<im.width;x++)if(pixels[(y*im.width+x)*4+3]>25){l=Math.min(l,x);r=Math.max(r,x);u=Math.min(u,y);b=y}
 let k=ppm*scale/im.height
 if(shade)shadow(x,bottom-4,Math.max(160,(r-l)*k*.58))
 ctx.drawImage(im,x-(l+r)*.5*k,bottom-b*k,im.width*k,im.height*k)
}
async function tile(key,x,y,bw,bh,tag,zoom=1,dx=0,dy=0) {
 const im=await photo(key)
 ctx.save();ctx.beginPath();ctx.rect(x,y,bw,bh);ctx.clip()
 let g=ctx.createLinearGradient(x,y,x+bw,y+bh)
 g.addColorStop(0,'#e9dfcf');g.addColorStop(1,'#cfc2ad')
 ctx.fillStyle=g;ctx.fillRect(x,y,bw,bh)
 const k=Math.max(bw/im.width,bh/im.height)*zoom
 ctx.drawImage(im,x+(bw-im.width*k)/2+dx,y+(bh-im.height*k)/2+dy,im.width*k,im.height*k)
 if(tag){ctx.fillStyle=ink;ctx.fillRect(x+18,y+bh-74,84,56);text(tag,x+60,y+bh-35,28,'#f7ebc8','Georgia','center')}
 ctx.restore();ctx.strokeStyle=line;ctx.lineWidth=1.5;ctx.strokeRect(x-7,y-7,bw+14,bh+14)
}
const roles=['Warden','Levy','Knight'],names=['重盾剑士','民兵','骑士与战马']
if(kind==='Company'){
 await tile('Warden_h-22',86,207,584,418,'01',1,0,49)
 await tile('Levy_h-12',729,207,584,418,'02',1,0,50)
 const xs=[409,1030,1924]
 for(let i=0;i<3;i++){
  await fit(['Warden_-9','Levy_-11','Knight_61'][i],xs[i],1441,401,i===2?3.43:2.03)
  text('0'+(i+1)+'   /   '+['WARDEN','LEVY','KNIGHT'][i],xs[i],1511,29,gold,'Georgia','center')
  text(names[i],xs[i],1577,48,ink,'SimSun','center')
 }
}
if(kind==='Views'){
 for(let i=0;i<3;i++){
 const y=[177,869,1562][i]
 text('0'+(i+1),82,y+42,29,gold,'Georgia')
 text(names[i],165,y+45,42)
 const keys=[0,i===0?-90:90,180,i===2?'p57':'p36']
 for(let j=0;j<4;j++){
 await fit(roles[i]+'_'+keys[j],375+j*615,y+601,i===2?164:278,j===3?(i===2?3.87:2.24):(i===2?3.43:2.03),j!==3)
 text(['正面','侧面','背面','俯视'][j],375+j*615,y+654,27,gold,'Microsoft YaHei','center')
 }
 if(i<2)rule(72,y+681,2456)
 }
}
if(kind==='Hands'||kind==='Profile'){
 const labels=kind==='Hands'?['剑柄 · 右手','盾内握把 · 左手','斧柄 · 右手','骑枪 · 右手','缰绳 · 左手','马镫 · 左脚']:['护鼻盔与锁子甲','绗缝衣与披肩','覆面盔与肩甲','战马头部','笼头与衔铁','羽冠与骑枪']
 const keys=kind==='Hands'?['Warden_r-43','Warden_l130','Levy_r31','Knight_r-36','Knight_l39','Knight_f73']:['Warden_h-22','Levy_h-12','Knight_h51','Bay_b59','Knight_b67','Knight_-56']
 for(let i=0;i<6;i++){
 let x=84+i%3*831,y=202+Math.floor(i/3)*819
 await tile(keys[i],x,y,766,698,'0'+(i+1),1,0,0)
 text(labels[i],x+383,y+764,38,ink,'SimSun','center')
 }
}
if(kind==='Stud'){
 await tile('Bay_b59',82,204,748,670,'01')
 await tile('Knight_b67',82,957,748,670,'02')
 await fit('Bay_90',1670,892,312,3.26)
 await fit('Knight_90',1328,1660,227,3.43)
 await tile('Knight_t90',1770,935,738,738,'03')

}
return c.toDataURL('image/png').split(',')[1]
}
;(async()=>{const b=await chromium.launch({channel:'msedge',headless:true,args:['--disable-gpu']})
try{const p=await b.newPage()
await p.evaluate(()=>window.images={})
for(const name of fs.readdirSync(root+'proofs').filter(k=>k.endsWith('.png'))){
 await p.evaluate(([k,v])=>{window.images[k]='data:image/png;base64,'+v},[name.slice(0,-4),fs.readFileSync(root+'proofs/'+name,'base64')])
}
for(const kind of ['Company','Hands','Views','Stud','Profile']){
console.log(kind)
const src=await p.evaluate(draw,{kind})
fs.writeFileSync(root+kind+'.png',Buffer.from(src,'base64'))
}
}finally{await b.close()}})()
