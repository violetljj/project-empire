import * as THREE from 'three';

const CAPACITY = 192;
const TAU = Math.PI * 2;
const FLAME = 0, EMBER = 1, WATER = 2, STEAM = 3, RING = 4, SOOT = 5;

// The visibility test runs at the displaced surface, including expanding shockwaves.
const sight = `
  uniform highp sampler2D vision;
  varying vec3 field;
  bool hidden() {
    ivec2 tile = ivec2(floor(field.xz));
    ivec2 size = textureSize(vision, 0);
    return any(lessThan(tile, ivec2(0))) || any(greaterThanEqual(tile, size)) || texelFetch(vision, tile, 0).b < .5;
  }`;

/** Reusable flame ribbon and one fixed-size GPU batch for foam, sparks, spray and steam. */
export class NavalCombatFx {
  readonly stream: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>;
  private readonly batch: THREE.Mesh<THREE.InstancedBufferGeometry, THREE.ShaderMaterial>;
  private readonly origin = this.attribute();
  private readonly velocity = this.attribute();
  private readonly style = this.attribute();
  private cursor = 0;
  private clock = 0;
  private expires = 0;

  constructor(scene: THREE.Scene, fog: THREE.DataTexture) {
    const uniforms = { vision: { value: fog }, clock: { value: 0 } };
    const material = new THREE.ShaderMaterial({
      uniforms, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false,
      vertexShader: `varying vec2 ribbon; varying vec3 field;
        void main() {
          ribbon = uv;
          vec3 centre = (modelMatrix * vec4(0., uv.y - 1., 0., 1.)).xyz;
          vec3 viewDir = vec3(viewMatrix[0].z, viewMatrix[1].z, viewMatrix[2].z);
          vec3 lateral = cross(normalize(modelMatrix[1].xyz), viewDir);
          lateral /= max(.01, length(lateral));
          field = centre + lateral * (uv.x-.5) * mix(.16,.53,uv.y);
          gl_Position = projectionMatrix * viewMatrix * vec4(field,1.);
        }`,
      fragmentShader: `${sight} uniform float clock; varying vec2 ribbon;
        void main() {
          if (hidden()) discard;
          float s = ribbon.y, phase = 24.*s-19.*clock;
          float plume = abs(2.*ribbon.x-1. + .23*s*sin(phase) + .11*s*sin(1.9*phase));
          float hot = 1.-smoothstep(.10,.72,plume);
          float alpha = (1.-smoothstep(.52,1.,plume)) * smoothstep(0.,.065,s) * (1.-smoothstep(.82,1.,s));
          if (alpha < .015) discard;
          vec3 pigment = mix(vec3(1.,.054,.005), vec3(1.46,.56,.042), hot);
          gl_FragColor = vec4(mix(pigment, vec3(1.55,.94,.41), hot*(1.-s)*.78), alpha);
          #include <colorspace_fragment>
        }`,
    });
    this.stream = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), material);
    this.stream.name = 'Greek fire jet';
    this.stream.frustumCulled = false;
    this.stream.renderOrder = 6;

    const quad = new THREE.PlaneGeometry(1, 1);
    const geometry = new THREE.InstancedBufferGeometry();
    geometry.setIndex(quad.index);
    geometry.setAttribute('position', quad.getAttribute('position'));
    geometry.setAttribute('uv', quad.getAttribute('uv'));
    geometry.setAttribute('birth', this.origin);
    geometry.setAttribute('drift', this.velocity);
    geometry.setAttribute('style', this.style);
    geometry.instanceCount = 0;
    const ink = new THREE.ShaderMaterial({
      uniforms, transparent: true, depthWrite: false, toneMapped: false, side: THREE.DoubleSide,
      vertexShader: `attribute vec4 birth, drift, style; uniform float clock;
        varying vec3 field; varying vec2 sprite; varying float age, kind, seed;
        void main() {
          float t = max(0.,clock-birth.w);
          age = t / drift.w;
          kind = style.y; seed = style.z;
          if (age >= 1.) { gl_Position = vec4(2.,2.,2.,1.); return; }
          sprite = uv * 2. - 1.;
          vec3 centre = birth.xyz + drift.xyz * t;
          centre.y -= .5*style.w*t*t;
          vec3 right = vec3(viewMatrix[0].x, viewMatrix[1].x, viewMatrix[2].x);
          vec3 up = vec3(viewMatrix[0].y, viewMatrix[1].y, viewMatrix[2].y);
          if (kind == 4.) {
            field = centre + vec3(sprite.x,0.,sprite.y) * style.x * (.10+.90*age);
          } else {
            float size = style.x * (kind == 3. || kind == 5. ? .55+1.4*age : 1.-.30*age);
            vec2 extent = kind == 2. ? vec2(.45,1.9) : kind == 1. ? vec2(.42,1.8) : vec2(1.);
            field = centre + (right*sprite.x*extent.x + up*sprite.y*extent.y)*size;
          }
          gl_Position = projectionMatrix * viewMatrix * vec4(field,1.);
        }`,
      fragmentShader: `${sight} varying vec2 sprite; varying float age, kind, seed;
        void main() {
          if (hidden()) discard;
          float r = length(sprite), alpha;
          vec3 pigment;
          if (kind == 4.) {
            float ripple = r + .012*sin(9.*atan(sprite.y,sprite.x)+seed);
            alpha = (1.-smoothstep(.016,.045+fwidth(r),abs(ripple-.91)))*.82;
            pigment = vec3(.68,.86,.86);
          } else if (kind == 0. || kind == 3. || kind == 5.) {
            float lobes = r + .085*sin(8.*sprite.x+seed)*sin(7.*sprite.y-3.*age+seed);
            alpha = 1.-smoothstep(.43,1.,lobes);
            if (kind == 0.) pigment = mix(vec3(1.24,.12,.009),vec3(1.52,.84,.21), (1.-age)*(1.-smoothstep(.12,.74,r)));
            else { pigment = kind == 3. ? vec3(.82,.91,.94) : vec3(.095,.081,.071); alpha *= kind == 3. ? .65 : .53; }
          } else {
            alpha = 1.-smoothstep(.28,1.,r);
            pigment = kind == 1. ? vec3(1.32,.52,.07) : mix(vec3(.34,.65,.74),vec3(.93,1.,1.),1.-r);
          }
          alpha *= 1.-smoothstep(.25,1.,age);
          if (alpha < .014) discard;
          gl_FragColor = vec4(pigment,alpha);
          #include <colorspace_fragment>
        }`,
    });
    this.batch = new THREE.Mesh(geometry, ink);
    this.batch.name = 'Naval spray, embers and shockwaves';
    this.batch.frustumCulled = this.batch.visible = false;
    this.batch.renderOrder = 7;
    scene.add(this.batch);
  }

  private attribute(): THREE.InstancedBufferAttribute {
    return new THREE.InstancedBufferAttribute(new Float32Array(CAPACITY * 4), 4).setUsage(THREE.DynamicDrawUsage);
  }

  private emit(x: number, y: number, z: number, vx: number, vy: number, vz: number,
    life: number, radius: number, kind: number, gravity = 0): void {
    const i = this.cursor;
    this.origin.setXYZW(i,x,y,z,this.clock);
    this.velocity.setXYZW(i,vx,vy,vz,life);
    this.style.setXYZW(i,radius,kind,i * 2.39996,gravity);
    this.origin.needsUpdate = this.velocity.needsUpdate = this.style.needsUpdate = true;
    this.batch.geometry.instanceCount = Math.max(this.batch.geometry.instanceCount, i+1);
    this.batch.visible = true;
    this.expires = Math.max(this.expires,this.clock+life);
    this.cursor = (i+1) % CAPACITY;
  }

  embers(x: number, y: number, z: number): void {
    this.emit(x,y,z,Math.random()-.5,.75+Math.random(),Math.random()-.5,.39,.064,EMBER,2);
  }

  landFire(x: number, y: number, z: number): void {
    this.emit(x,y+.19,z,0,.27,0,.43,.30,FLAME);
    this.embers(x,y+.20,z);
  }

  impact(x: number, y: number, z: number, kind: 'fire_stream' | 'cannonball'): void {
    if (kind === 'fire_stream') {
      this.landFire(x,y,z);
      for (let i = 0; i < 5; i++) this.emit(x,y+.11,z,.44*Math.cos(i*2.4),.78+i*.086,.38*Math.sin(i*2.4),.86,.27,STEAM);
    } else {
      this.emit(x,y+.39,z,0,.45,0,.34,.52,FLAME);
      this.splash(x,y,z,1);
    }
  }

  private splash(x: number, y: number, z: number, scale: number): void {
    this.emit(x,y+.054,z,0,0,0,1.05,2.05*scale,RING);
    for (let i = 0; i < 19; i++) {
      const a = i*2.39996, spread = (.22+(i%7)*.20)*scale;
      const speed = (4.2 + (1.5 - spread)*1.15)*scale;
      this.emit(x,y+.12,z,Math.cos(a)*spread,speed,Math.sin(a)*spread,.80+(i%5)*.045,.11+(i%3)*.046,WATER,10*scale);
    }
    for (let i = 0; i < 4; i++) this.emit(x,y+.32,z,.50*Math.cos(i*1.57),.9,.50*Math.sin(i*1.57),.83,.32,STEAM);
  }

  raftBlast(x: number, y: number, z: number): void {
    this.splash(x,y,z,1.35);
    this.emit(x,y+.075,z,0,0,0,1.28,3.58,RING);
    for (let i = 0; i < 10; i++) {
      const a = TAU*i/10, dx = Math.cos(a), dz = Math.sin(a);
      this.emit(x+.13*dx,y+.36,z+.13*dz,1.38*dx,1.24+i%3,1.38*dz,.55+i*.018,.64,FLAME);
      this.emit(x,y+.49,z,.58*dx,1.47+i%3*.3,.58*dz,1.34,.62,SOOT);
      this.emit(x,y+.48,z,2.65*dx,3.4,2.65*dz,.72,.089,EMBER,6.5);
    }
  }

  update(dt: number): void {
    this.clock += dt;
    this.stream.material.uniforms.clock!.value = this.clock;
    if (this.batch.visible && this.clock >= this.expires) {
      this.batch.visible = false;
      this.cursor = this.batch.geometry.instanceCount = 0;
    }
  }

  dispose(): void {
    this.batch.removeFromParent();
    this.batch.geometry.dispose();
    this.batch.material.dispose();
    this.stream.geometry.dispose();
    this.stream.material.dispose();
  }
}
