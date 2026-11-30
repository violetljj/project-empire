// Runs inside the offline material baker. The historical terrain is the only mesh submitted.
import * as THREE from 'three';
import { buildTerrainRig } from '@pinned-terrain';

function bake(map, resolution) {
  const textures = new Map([...document.images].map(image => {
    const texture = new THREE.Texture(image);
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.needsUpdate = true;
    return [image.id, texture];
  }));
  const rig = buildTerrainRig(map, { getTexture: key => textures.get(key) }, null, 1, 'forest');
  rig.fullyVisible.value = true;
  const mesh = rig.terrainMesh;
  const geometry = mesh.geometry;

  // Evaluate the original material blend, woodland tint, road wear, damp soil and slopes
  // in world-space UVs. Stop before lights, shadows, fog, tone mapping and postprocessing.
  const surface = mesh.material;
  const configure = surface.onBeforeCompile.bind(surface);
  surface.onBeforeCompile = (shader, renderer) => {
    configure(shader, renderer);
    const cut = shader.fragmentShader.indexOf('#include <emissivemap_fragment>');
    if (cut < 0 || !shader.fragmentShader.includes('grassSlope')) throw Error('Historical R2 shader changed');
    shader.fragmentShader = shader.fragmentShader.slice(0, cut) + `
      gl_FragColor = vec4(diffuseColor.rgb, 1.0);
      #include <colorspace_fragment>
    }`;
  };
  const renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true });
  const gl = renderer.getContext();
  const debug = gl.getExtension('WEBGL_debug_renderer_info');
  const driver = debug && gl.getParameter(debug.UNMASKED_RENDERER_WEBGL);
  if (!/SwiftShader/i.test(driver)) throw Error('Terrain bake requires software ANGLE: ' + driver);
  renderer.debug.onShaderError = (context, program, vs, fs) => {
    throw Error([program && context.getProgramInfoLog(program), context.getShaderInfoLog(vs), context.getShaderInfoLog(fs)].join('\n'));
  };
  renderer.setSize(resolution, Math.round(resolution * map.height / map.width), false);
  const scene = new THREE.Scene();
  scene.add(mesh);
  const { width, height } = map;
  const camera = new THREE.OrthographicCamera(-width/2,width/2,height/2,-height/2,.1,300);
  camera.position.set(width/2,200,height/2);
  camera.up.set(0,0,-1);
  camera.lookAt(width/2,0,height/2);
  renderer.render(scene, camera);
  const image = renderer.domElement.toDataURL('image/png').split(',')[1];
  if (!image || gl.getError() !== gl.NO_ERROR) throw Error('Could not bake terrain albedo');

  const pos = geometry.attributes.position;
  const positions = Array.from(pos.array), normals = Array.from(geometry.attributes.normal.array);
  const indices = Array.from(geometry.index.array);
  const uv = [], values = [];
  for (let i = 0; i < pos.count; i++) {
    uv.push(pos.getX(i) / width, pos.getZ(i) / height);
    values.push(pos.getY(i));
  }
  if (values.length !== (width+1)*(height+1)) throw Error('Unexpected terrain corner lattice');
  const terrain = { positions, normals, indices, uv, base_texture: 'terrain-albedo.png', roughness: .97,
    height_grid: { width: width+1, height: height+1, x0: 0, z0: 0, step: 1, values } };
  renderer.dispose();
  return { terrain, image, driver };
}

window.addEventListener('load', () => {
  try {
    const result = bake(JSON.parse(document.getElementById('map').textContent), Number(document.body.dataset.resolution));
    document.documentElement.innerHTML = '<body><pre id="payload"></pre></body>';
    document.getElementById('payload').textContent = JSON.stringify(result);
  } catch (error) {
    document.documentElement.innerHTML = '<body><pre id="failure"></pre></body>';
    document.getElementById('failure').textContent = String(error.stack || error);
  }
});
