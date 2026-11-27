import * as THREE from 'three';

// A fallback model needs two draw calls at most. All painted
// faces share one vertex-coloured primitive; only the heraldry uses a second slot.
const painted = new THREE.MeshStandardMaterial({
  name: 'Painted timber, canvas and metal', vertexColors: true, roughness: .77, flatShading:true, side:THREE.DoubleSide,
});
export const box = new THREE.BoxGeometry();
export const cylinder = new THREE.CylinderGeometry(1,1,1,8);
export const round = new THREE.IcosahedronGeometry(1,0);

export type Point = [number,number,number];
export type Paint = number | 'team';

export class PaintedParts {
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

  spar(a:Point,b:Point,radius:number,paint:Paint): void {
    const dx=b[0]-a[0],dy=b[1]-a[1],dz=b[2]-a[2];
    this.part(cylinder,[(a[0]+b[0])*.5,(a[1]+b[1])*.5,(a[2]+b[2])*.5],
      [radius,Math.hypot(dx,dy,dz),radius],paint,Math.atan2(dx,dz),0,Math.atan2(Math.hypot(dx,dz),dy));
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
