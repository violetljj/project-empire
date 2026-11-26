import * as THREE from 'three';
import type { MapDocument, TerrainType } from '@empire/contracts';

const ELEVATION_STEP = 0.75;

function terrainRgb(t: TerrainType, x: number, y: number): [number, number, number] {
  const jitter = ((((x * 73 + y * 31) ^ (x * 19 - y * 13)) & 15) - 7) * 0.006;
  switch (t) {
    case 'meadow':
      return [0.35 + jitter, 0.56 + jitter, 0.24 + jitter];
    case 'dirt':
      return [0.55 + jitter, 0.44 + jitter, 0.30 + jitter];
    case 'sand':
      return [0.76 + jitter, 0.68 + jitter, 0.46 + jitter];
    case 'rock':
      return [0.47 + jitter, 0.45 + jitter, 0.42 + jitter];
    case 'shallow_water':
      return [0.42 + jitter, 0.54 + jitter, 0.46 + jitter];
    case 'deep_water':
      return [0.16 + jitter, 0.32 + jitter, 0.44 + jitter];
    case 'snow':
      return [0.85 + jitter, 0.88 + jitter, 0.90 + jitter];
    case 'grass':
    default:
      return [0.29 + jitter, 0.49 + jitter, 0.22 + jitter];
  }
}

export interface TerrainRig {
  group: THREE.Group;
  terrainMesh: THREE.Mesh;
  waterMesh: THREE.Mesh;
  fogTexture: THREE.DataTexture;
  fogOverlayMesh: THREE.Mesh;
  updateFog: (fogGrid: Uint8Array) => void;
  updateWater: (elapsedSec: number) => void;
  getHeightAtWorld: (wx: number, wz: number) => number;
}

/**
 * Builds stylized terraced 3D terrain mesh + translucent stylized water plane
 * + GPU smooth bilinearly filtered Dual-Layer Fog of War overlay shader.
 */
export function buildTerrainRig(map: MapDocument): TerrainRig {
  const group = new THREE.Group();
  const w = map.width;
  const h = map.height;

  // Vertex grid of (w + 1) x (h + 1)
  const vxCount = w + 1;
  const vzCount = h + 1;
  const positions = new Float32Array(vxCount * vzCount * 3);
  const colors = new Float32Array(vxCount * vzCount * 3);
  const uvs = new Float32Array(vxCount * vzCount * 2);

  const sampleElev = (tx: number, ty: number) => {
    const cx = Math.max(0, Math.min(w - 1, tx));
    const cy = Math.max(0, Math.min(h - 1, ty));
    return (map.elevation[cy * w + cx] ?? 1) * ELEVATION_STEP;
  };

  for (let vz = 0; vz < vzCount; vz++) {
    for (let vx = 0; vx < vxCount; vx++) {
      const i = vz * vxCount + vx;
      // Average surrounding 4 tiles for smooth natural medieval slopes
      const e =
        (sampleElev(vx - 1, vz - 1) +
          sampleElev(vx, vz - 1) +
          sampleElev(vx - 1, vz) +
          sampleElev(vx, vz)) *
        0.25;

      positions[i * 3] = vx;
      positions[i * 3 + 1] = e;
      positions[i * 3 + 2] = vz;

      const t = map.terrain[Math.min(h - 1, vz) * w + Math.min(w - 1, vx)] ?? 'grass';
      const [r, g, b] = terrainRgb(t, vx, vz);
      colors[i * 3] = r;
      colors[i * 3 + 1] = g;
      colors[i * 3 + 2] = b;

      uvs[i * 2] = vx / w;
      uvs[i * 2 + 1] = vz / h;
    }
  }

  const indices: number[] = [];
  for (let z = 0; z < h; z++) {
    for (let x = 0; x < w; x++) {
      const a = z * vxCount + x;
      const b = a + 1;
      const c = a + vxCount;
      const d = c + 1;
      indices.push(a, c, b, b, c, d);
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  geo.setIndex(indices);
  geo.computeVertexNormals();

  const terrainMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.92,
    metalness: 0.02,
    flatShading: true,
  });
  const terrainMesh = new THREE.Mesh(geo, terrainMat);
  terrainMesh.receiveShadow = true;
  group.add(terrainMesh);

  // Stylized reflective water plane
  const waterGeo = new THREE.PlaneGeometry(w, h, 32, 32);
  waterGeo.rotateX(-Math.PI / 2);
  const waterMat = new THREE.MeshStandardMaterial({
    color: 0x266c8e,
    roughness: 0.22,
    metalness: 0.18,
    transparent: true,
    opacity: 0.84,
  });
  const waterMesh = new THREE.Mesh(waterGeo, waterMat);
  waterMesh.position.set(w / 2, 0.36, h / 2);
  waterMesh.receiveShadow = true;
  group.add(waterMesh);

  // Dual-Layer Smooth GPU Fog of War Shader draped slightly above terrain
  const fogData = new Uint8Array(w * h * 4);
  const fogTexture = new THREE.DataTexture(fogData, w, h, THREE.RGBAFormat);
  fogTexture.magFilter = THREE.LinearFilter;
  fogTexture.minFilter = THREE.LinearFilter;
  fogTexture.needsUpdate = true;

  const fogOverlayGeo = geo.clone();
  const fogPos = fogOverlayGeo.getAttribute('position');
  for (let i = 0; i < fogPos.count; i++) {
    fogPos.setY(i, fogPos.getY(i) + 0.04);
  }
  fogPos.needsUpdate = true;

  const fogMat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: {
      uFogTex: { value: fogTexture },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform sampler2D uFogTex;
      varying vec2 vUv;
      void main() {
        float state = texture2D(uFogTex, vUv).r;
        // state: 0.0 = Unexplored (dark ink shroud), 0.5 = Explored (dimmed haze), 1.0 = Visible (clear)
        float alpha = 1.0 - smoothstep(0.08, 0.92, state);
        if (state < 0.45) {
          alpha = mix(0.94, 0.52, smoothstep(0.0, 0.45, state));
        } else {
          alpha = mix(0.52, 0.0, smoothstep(0.45, 0.95, state));
        }
        gl_FragColor = vec4(0.04, 0.05, 0.07, alpha);
      }
    `,
  });

  const fogOverlayMesh = new THREE.Mesh(fogOverlayGeo, fogMat);
  fogOverlayMesh.renderOrder = 10;
  group.add(fogOverlayMesh);

  const updateFog = (fogGrid: Uint8Array) => {
    for (let i = 0; i < w * h; i++) {
      const f = fogGrid[i] ?? 0;
      const val = f === 2 ? 255 : f === 1 ? 120 : 0;
      const o = i * 4;
      fogData[o] = val;
      fogData[o + 1] = val;
      fogData[o + 2] = val;
      fogData[o + 3] = 255;
    }
    fogTexture.needsUpdate = true;
  };

  const updateWater = (elapsedSec: number) => {
    waterMesh.position.y = 0.35 + Math.sin(elapsedSec * 1.8) * 0.025;
  };

  const getHeightAtWorld = (wx: number, wz: number) => {
    const tx = Math.max(0, Math.min(w - 1, Math.floor(wx)));
    const ty = Math.max(0, Math.min(h - 1, Math.floor(wz)));
    return (map.elevation[ty * w + tx] ?? 1) * ELEVATION_STEP;
  };

  return {
    group,
    terrainMesh,
    waterMesh,
    fogTexture,
    fogOverlayMesh,
    updateFog,
    updateWater,
    getHeightAtWorld,
  };
}
