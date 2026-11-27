import * as THREE from 'three';

const timber = new THREE.MeshStandardMaterial({ color: 0x7b5536, roughness: .91, flatShading: true });
const iron = new THREE.MeshStandardMaterial({ color: 0x42444a, roughness: .56, metalness: .52 });
const copper = new THREE.MeshStandardMaterial({ color: 0xac683c, roughness: .5, metalness: .47 });
const oil = new THREE.MeshStandardMaterial({ color: 0xbf591d, emissive: 0x8f2a0c, roughness: .63 });

export function createTacticalFallback(key: string, team: THREE.Material): THREE.Group | null {
  if (key !== 'field_stakes' && key !== 'turret_boiling_oil' && key !== 'turret_springald' && key !== 'turret_cannon') return null;
  const group = new THREE.Group();
  group.name = key;
  const part = (geometry: THREE.BufferGeometry, material: THREE.Material, x: number, y: number, z: number) => {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(x, y, z);
    mesh.castShadow = mesh.receiveShadow = true;
    group.add(mesh);
    return mesh;
  };
  const box = (x: number, y: number, z: number, w: number, h: number, d: number, material: THREE.Material = timber) =>
    part(new THREE.BoxGeometry(w, h, d), material, x, y, z);
  if (key === 'field_stakes') {
    for (const x of [-.27, 0, .27]) {
      part(new THREE.ConeGeometry(.063, .51, 5), timber, x, .192, .04).rotation.x = .54;
      part(new THREE.ConeGeometry(.052, .40, 5), timber, x, .164, -.02).rotation.x = -.54;
    }
    box(0,.16,0,.69,.06,.07);
    box(-.22,.19,.042,.067,.053,.018,team);
    return group;
  }
  for (const x of [-.25, .25]) box(x,.054,0,.095,.108,.59);
  box(0,.125,0,.60,.071,.50);
  box(.259,.125,.19,.074,.08,.21,team);
  if (key === 'turret_boiling_oil') {
    part(new THREE.CylinderGeometry(.235,.16,.21,10), copper, 0,.35,0);
    part(new THREE.CylinderGeometry(.22,.22,.025,10), oil, 0,.459,0);
    box(0,.42,.22,.18,.045,.21,copper).rotation.x = .26;
  } else if (key === 'turret_springald') {
    box(0,.29,0,.12,.24,.46);
    for (const sign of [-1,1]) {
      box(.16*sign,.42,.03,.39,.055,.064).rotation.y = sign*.35;
    }
    box(0,.445,.08,.022,.022,.55,iron);
  } else {
    for (const x of [-.15, .15])
      part(new THREE.CylinderGeometry(.107,.107,.056,10), timber,x,.226,-.12).rotation.z = Math.PI/2;
    part(new THREE.CylinderGeometry(.079,.121,.58,12), copper,0,.37,.05).rotation.x = Math.PI/2;
    part(new THREE.CylinderGeometry(.053,.053,.014,12), iron,0,.37,.347).rotation.x = Math.PI/2;
  }
  return group;
}
