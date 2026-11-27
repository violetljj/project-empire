import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

const keys = new Set(['bamboo_grove','sakura_tree','prop_bamboo_bridge','prop_chinese_archway',
  'prop_torii_gate','prop_stone_lantern','prop_desert_obelisk','prop_nordic_runestone']);

/** Small vertex-painted prototypes; all copies share their geometry just as a loaded GLB does. */
export class CulturalFallbacks {
  private readonly prototypes = new Map<string, THREE.Group>();
  private readonly ink = new THREE.MeshStandardMaterial({name:'Painted wood and stone', vertexColors:true, roughness:.90});

  create(id: string): THREE.Group | null {
    if (!keys.has(id)) return null;
    let model = this.prototypes.get(id);
    if (!model) {
      model = makeModel(id,this.ink);
      this.prototypes.set(id,model);
    }
    return model.clone(true);
  }
}

function makeModel(id: string, material: THREE.Material): THREE.Group {
  const out = new THREE.Group(), parts: THREE.BufferGeometry[] = [];
  const pose = new THREE.Object3D(), paint = new THREE.Color();
  const stamp = (geometry: THREE.BufferGeometry, rgb: number, x: number,y: number,z: number,
    sx: number,sy: number,sz: number, tilt = 0, yaw = 0) => {
    pose.rotation.set(0,yaw,tilt,'YXZ'); pose.position.set(x,y,z); pose.scale.set(sx,sy,sz); pose.updateMatrix();
    geometry.applyMatrix4(pose.matrix);
    const count = geometry.getAttribute('position').count, colors = new Float32Array(count*3);
    paint.setHex(rgb);
    for (let i=0; i<count; i++) paint.toArray(colors,i*3);
    geometry.setAttribute('color',new THREE.BufferAttribute(colors,3));
    parts.push(geometry);
  };
  const block = (x:number,y:number,z:number,w:number,h:number,d:number,rgb:number,tilt=0) =>
    stamp(new THREE.BoxGeometry(),rgb,x,y,z,w,h,d,tilt);
  const stem = (x:number,y:number,z:number,r:number,h:number,rgb:number,tilt=0,ratio=.93) =>
    stamp(new THREE.CylinderGeometry(ratio,1,1,7),rgb,x,y,z,r,h,r,tilt);
  const crown = (x:number,y:number,z:number,w:number,h:number,d:number,rgb:number,tilt:number,yaw:number) =>
    stamp(new THREE.SphereGeometry(1,7,4),rgb,x,y,z,w,h,d,tilt,yaw);
  const finish = (name:string) => {
    const combined = mergeGeometries(parts)!;
    const mesh = new THREE.Mesh(combined,material);
    mesh.name = name; mesh.castShadow = mesh.receiveShadow = true;
    out.add(mesh);
    for (const geometry of parts) geometry.dispose();
    parts.length = 0;
  };
  const stone = 0x877f71, moss = 0x7e8573, vermilion = 0xb4402c, slate = 0x4c535a;
  if (id === 'sakura_tree' || id === 'bamboo_grove') {
    const sakura = id === 'sakura_tree';
    const pink = [0xf9d9d9,0xe7a1b3,0xf3bcc0,0xf8c9d5];
    const jade = [0x749451,0x92aa6d,0x5d8150,0x899b51];
    if (sakura) {
      stem(-.06,.69,.02,.16,1.40,0x654b43,.13,.70);
      for (let i=0;i<4;i++) {
        const a = i*1.57;
        stamp(new THREE.CylinderGeometry(.05,.09,1.07,6),0x745147,
          .27*Math.cos(a)-.10,1.65,.27*Math.sin(a),1,1,1,-.58,-a);
      }
    } else {
      for (let i=0;i<7;i++) {
        const a=i*2.4, x=.29*Math.sin(a), z=.28*Math.cos(a), h=2.35+(i%4)*.24, tilt=x*.34;
        stem(x,h/2,z,.035+(i%2)*.008,h,jade[i%4]!,tilt);
        for (let j=1;j<6;j++) {
          const y=j*h/6;
          stem(x+(h/2-y)*Math.sin(tilt),y,z,.047,.027,0xacb779,tilt);
        }
      }
    }
    finish(sakura?'Sakura bark':'Bamboo culms');
    for (let i=0;i<12;i++) {
      const a=i*2.40, tier=Math.floor(i/4), r=.57-tier*.17;
      const x=r*Math.cos(a),z=r*Math.sin(a);
      crown(x,1.98+tier*.41+.08*Math.cos(a),z,sakura?.60:.46,sakura?.30:.095,
        sakura?.53:.20,(sakura?pink:jade)[i%4]!,sakura?.12:.31,-a);
      if (i%4===3) finish((sakura?'Sakura':'Bamboo')+' Canopy '+tier);
    }
  } else if (id==='prop_chinese_archway' || id==='prop_torii_gate') {
    const torii=id==='prop_torii_gate';
    for (const sign of [-1,1]) {
      const x=sign*.77;
      stem(x,.14,0,.16,.28,stone);
      stem(x,1.05,0,.103,1.88,vermilion,sign*.044);
      block(sign*1.07,2.08,0,.41,.13,torii?.28:.50,slate,sign*.16);
    }
    block(0,1.61,0,1.98,.12,.18,vermilion);
    block(0,1.98,0,2.30,.14,.23,vermilion);
    block(0,2.06,0,2.12,.10,torii?.29:.60,slate);
    block(0,1.80,0,torii?.12:.44,.27,.20,torii?vermilion:0xb38f4e);
    if (!torii) {
      for (const x of [-.50,.50]) block(x,1.82,0,.13,.28,.20,0x917144);
      block(0,2.15,0,1.52,.13,.48,0x687879);
    }
    finish(id);
  } else if (id==='prop_bamboo_bridge') {
    for (let i=-8;i<=8;i++) {
      const x=i*.164, rise=.13*(1-(x/1.40)**2);
      block(x,.14+rise,0,.156,.096,.91,i%3===0?0xb69262:0xa38858,-x*.14);
    }
    for (const z of [-.45,.45]) {
      for (const x of [-1.30,0,1.30]) stem(x,.31,z,.046,.58,0x6f7349);
      for (const s of [-1,1]) block(s*.66,.61,z,1.35,.06,.06,0x838a51,-s*.09);
    }
    finish(id);
  } else if (id==='prop_stone_lantern') {
    stem(0,.11,0,.28,.22,moss);
    stem(0,.45,0,.12,.57,stone);
    block(0,.79,0,.44,.09,.44,stone);
    block(0,.93,0,.24,.23,.24,0xe5b47a);
    for (const x of [-.15,.15]) for(const z of [-.15,.15]) block(x,.93,z,.055,.25,.055,moss);
    stamp(new THREE.ConeGeometry(1,1,4),moss,0,1.16,0,.39,.28,.39,0,Math.PI/4);
    stem(0,1.34,0,.076,.19,stone,0,.16);
    finish(id);
  } else if (id==='prop_desert_obelisk') {
    block(0,.12,0,.63,.24,.63,0xaf895e);
    stamp(new THREE.CylinderGeometry(.185,.31,1.92,4),0xc7a271,0,1.15,0,1,1,1,0,Math.PI/4);
    stamp(new THREE.ConeGeometry(.185,.38,4),0xf0c16b,0,2.30,0,1,1,1,0,Math.PI/4);
    for (let i=0;i<4;i++) block(0,.67+i*.28,.179-i*.011,.077,.075,.018,0x9f7252);
    finish(id);
  } else {
    crown(0,.74,0,.43,.87,.23,0x6c7880,-.10,.23);
    block(-.02,.78,.205,.038,.52,.022,0xc88863,-.12);
    block(.073,.88,.207,.035,.27,.022,0xc88863,-.66);
    block(.042,.70,.210,.033,.19,.025,0xc88863,.73);
    finish(id);
  }
  return out;
}
