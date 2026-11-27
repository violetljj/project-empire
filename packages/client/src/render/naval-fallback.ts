import * as THREE from 'three';

// Silhouettes remain identifiable while the fleet GLBs are missing. All painted
// faces share one vertex-coloured primitive; only the heraldry uses a second slot.
const painted = new THREE.MeshStandardMaterial({
  name: 'Shipwright timber and canvas', vertexColors: true, roughness: .77, flatShading:true, side:THREE.DoubleSide,
});
const box = new THREE.BoxGeometry();
const cylinder = new THREE.CylinderGeometry(1,1,1,8);
const round = new THREE.IcosahedronGeometry(1,0);
const wood = 0x915e39, oak = 0xbb8751, dark = 0x553d31, ivory = 0xe5cf9b;
type Point = [number,number,number];
type Paint = number | 'team';

class Shipwright {
  private readonly faces: number[] = [];
  private readonly livery: number[] = [];
  private readonly colours: number[] = [];
  private readonly dye = new THREE.Color();
  private readonly vertex = new THREE.Vector3();
  private readonly pose = new THREE.Object3D();

  private push(x:number, y:number, z:number, paint:Paint): void {
    if (paint === 'team') { this.livery.push(x,y,z); return; }
    this.faces.push(x,y,z);
    this.colours.push(this.dye.r,this.dye.g,this.dye.b);
  }

  tri(a:Point,b:Point,c:Point,paint:Paint): void {
    if (paint !== 'team') this.dye.setHex(paint);
    this.push(...a,paint); this.push(...b,paint); this.push(...c,paint);
  }

  quad(a:Point,b:Point,c:Point,d:Point,paint:Paint): void {
    this.tri(a,b,c,paint); this.tri(a,c,d,paint);
  }

  part(shape:THREE.BufferGeometry, at:Point, size:Point, paint:Paint, yaw=0, roll=0, pitch=0): void {
    this.pose.position.set(...at); this.pose.rotation.set(pitch,yaw,roll,'YXZ');
    this.pose.scale.set(...size); this.pose.updateMatrix();
    const positions=shape.getAttribute('position'), indices=shape.index;
    if (paint !== 'team') this.dye.setHex(paint);
    for (let i=0; i<(indices?.count ?? positions.count); i++) {
      this.vertex.fromBufferAttribute(positions,indices ? indices.getX(i) : i).applyMatrix4(this.pose.matrix);
      this.push(this.vertex.x,this.vertex.y,this.vertex.z,paint);
    }
  }

  finish(team:THREE.Material): THREE.Group {
    const group = new THREE.Group();
    for (const [vertices, material] of [[this.faces,painted],[this.livery,team]] as const) {
      if (!vertices.length) continue;
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position',new THREE.Float32BufferAttribute(vertices,3));
      if (material===painted) geo.setAttribute('color',new THREE.Float32BufferAttribute(this.colours,3));
      geo.computeVertexNormals();
      const mesh = new THREE.Mesh(geo,material);
      mesh.castShadow = mesh.receiveShadow = true;
      group.add(mesh);
    }
    return group;
  }
}

function sail(yard:Shipwright, z:number, height:number, halfWidth:number): void {
  const top = height*.87, bottom = height*.43;
  yard.part(cylinder,[0,height*.5,z],[.028,height,.028],dark);
  yard.part(box,[0,top,z],[2.15*halfWidth,.036,.042],oak);
  const tiers = [bottom,bottom+.12*(top-bottom),bottom+.49*(top-bottom),top];
  for (let j=0;j<3;j++) {
    const edge=(x:number,k:number):Point => {
      const v=(tiers[k]!-bottom)/(top-bottom);
      return [x*(.80+.20*v)*halfWidth,tiers[k]!+.026*x*x,z+.105*Math.sin(v*Math.PI)+.071*(1-x*x)];
    };
    for (let i=0;i<4;i++) {
      const a=i*.5-1, b=a+.5;
      const tint = j===0 ? 'team' : i%2 ? ivory : 0xddc08c;
      yard.quad(edge(a,j),edge(b,j),edge(b,j+1),edge(a,j+1),tint);
      if (tint==='team') yard.quad(edge(a,j+1),edge(b,j+1),edge(b,j),edge(a,j),tint);
    }
  }
  const a:Point=[0,height,z], b:Point=[0,height-.13,z], c:Point=[.24,height-.055,z-.055];
  yard.tri(a,b,c,'team'); yard.tri(c,b,a,'team');
}

function hull(yard:Shipwright,w:number,l:number): void {
  // Bulwark, chine and keel narrow toward a raised stem, with a broad transom aft.
  const stations = [[-1,.43,.31],[-.74,.88,.27],[-.22,1,.245],[.36,.91,.25],[.77,.52,.28],[1,.025,.38]];
  let prev:Point[] = [];
  for (const [z=0,width=0,height=0] of stations) {
    const beam=width*w, at=z*l, rail=height+.045*w;
    const ring:Point[]=[[-beam,rail,at],[-beam*.97,rail-.045,at],[-beam*.83,.095,at],
      [0,.008,at],[beam*.83,.095,at],[beam*.97,rail-.045,at],[beam,rail,at]];
    if (prev.length) {
      const paint: Paint[]=[oak,wood,dark,dark,wood,oak,0xc69b65];
      for (let i=0;i<ring.length;i++) {
        const j=(i+1)%ring.length;
        yard.quad(prev[i]!,prev[j]!,ring[j]!,ring[i]!,paint[i]!);
      }
    } else {
      for (let i=1;i<ring.length-1;i++) yard.tri(ring[0]!,ring[i+1]!,ring[i]!,wood);
    }
    prev=ring;
  }
}

// Sizes are half-beam and half-length in world tiles. Forward is local +Z.
const hulls: Record<string,readonly [number,number]> = {
  fishing_boat:[.37,.74], transport_ship:[.56,.99], war_galley:[.43,1.09],
  fire_ship:[.48,1.04], demolition_raft:[.44,.81], cannon_galleon:[.64,1.31],
};

function ship(yard:Shipwright,id:string,w:number,l:number): void {
  if (id==='demolition_raft') {
    for (let i=-2;i<=2;i++) yard.part(cylinder,[i*w*.39,.12,0],[w*.24,2*l,w*.24],i%2?wood:oak,0,0,Math.PI*.5);
    for (const z of [-.47,.47]) yard.part(box,[0,.23,z*l],[1.93*w,.082,.14],dark);
    for (const z of [-.34,.23]) for (const x of [-.37,.37]) {
      yard.part(cylinder,[x*w,.39,z*l],[.15,.30,.15],0x88532e);
      yard.part(cylinder,[x*w,.43,z*l],[.156,.055,.156],dark);
    }
    yard.part(box,[0,.52,-.66*l],[.033,.64,.032],wood);
    yard.part(box,[.105,.78,-.66*l],[.21,.115,.017],'team');
    return;
  }
  hull(yard,w,l);
  const tall = id==='cannon_galleon';
  sail(yard,-l*.07,tall?1.68:id==='fishing_boat'?.91:1.26,w*.89);
  if (tall) {
    sail(yard,-l*.56,1.17,w*.60);
    yard.part(box,[0,.39,-l*.61],[1.42*w,.16,.48*l],wood);
    for (const side of [-1,1]) for(const z of [-.33,.13,.49]) {
      yard.part(cylinder,[side*w*.92,.31,z*l],[.060,.25,.060],0x3c4548,0,Math.PI*.5);
    }
  } else if (id==='transport_ship') {
    for (const z of [-.57,-.33,.19,.46]) yard.part(box,[0,.32,z*l],[w*1.47,.047,.11],oak);
  } else if (id==='war_galley') {
    for (const side of [-1,1]) for (let n=0;n<5;n++) {
      const z=(n*.23-.60)*l;
      yard.part(box,[side*w*1.24,.18,z],[w*.92,.033,.051],oak,side*.31,-side*.23);
    }
  } else if (id==='fire_ship') {
    yard.part(cylinder,[0,.37,.58*l],[.12,.56,.12],0xb6883e,0,0,1.42);
    for (const x of [-.43,.43]) yard.part(round,[x*w,.38,-.48*l],[.16,.17,.17],0x885534);
  } else {
    yard.part(cylinder,[.11,.33,-.36*l],[.14,.20,.14],0x9b7545);
    yard.part(cylinder,[.11,.421,-.36*l],[.145,.023,.145],dark);
    yard.part(box,[-.17,.31,.32*l],[.21,.085,.32],0x9c9874);
  }
}

function fishSchool(yard:Shipwright,deep:boolean): void {
  const silver = deep ? 0x80aeb6 : 0xb0ccc3;
  const swimmers = [[-.33,.18,.15],[.17,.28,-.41],[.03,-.27,.32],[.39,-.12,-.20]];
  for (const [x=0,z=0,yaw=0] of swimmers) {
    const scale = deep ? 1.17 : 1, y=.076;
    const dx=Math.sin(yaw), dz=Math.cos(yaw);
    yard.part(round,[x,y,z],[.076*scale,.068*scale,.19*scale],silver,yaw);
    yard.part(round,[x-dx*.195*scale,y,z-dz*.195*scale],[.078*scale,.064,.051],0x64959f,yaw);
    yard.part(round,[x+dx*.015,y+.053,z+dz*.015],[.023,.056,.071],0x537782,yaw);
  }
}

function landing(yard:Shipwright): void {
  for (const x of [-.86,.86]) for (const z of [-1.08,0,1.08]) {
    yard.part(cylinder,[x,-.16,z],[.098,.98,.098],dark);
  }
  for (let i=0;i<13;i++) yard.part(box,[0,.245,(i-6)*.185],[2.02,.14,.17],i%3?wood:oak);
  yard.part(box,[0,.56,-.68],[1.42,.50,.71],oak);
  for (const sign of [-1,1]) {
    yard.part(box,[sign*.38,.92,-.68],[.84,.095,.93],0x976d42,0,-sign*.32);
  }
  yard.part(box,[.84,.89,.72],[.06,1.30,.06],dark);
  yard.part(box,[.66,1.38,.72],[.32,.20,.03],'team');
}

export function createNavalFallback(id:string,team:THREE.Material): THREE.Group | undefined {
  const dims = Object.hasOwn(hulls,id) ? hulls[id] : undefined;
  if (!dims && id!=='shore_fish' && id!=='deep_fish' && id!=='dock') return;
  const yard = new Shipwright();
  if (dims) ship(yard,id,...dims);
  else if (id==='dock') landing(yard);
  else fishSchool(yard,id==='deep_fish');
  return yard.finish(team);
}
