import * as THREE from 'three';

let installed = false;

/**
 * Upgrade Three.js's built-in PCFSoftShadowMap (which ignores shadow.radius and uses a rigid
 * 1-texel 3x3 box) to a silky, Gaussian-weighted 16-tap IGN-rotated Vogel disk.
 * Fast 5-tap early-out keeps open sunlit ground & deep shadow interiors nearly free,
 * while shadow edges get a smooth, creamy, speckle-free daylight penumbra transition.
 */
export function installSoftShadowFilter(): void {
  if (installed) return;
  const chunk = THREE.ShaderChunk.shadowmap_pars_fragment;
  const startMarker = '#elif defined( SHADOWMAP_TYPE_PCF_SOFT )';
  const endMarker = '#elif defined( SHADOWMAP_TYPE_VSM )';
  const start = chunk.indexOf(startMarker);
  const end = chunk.indexOf(endMarker);
  if (start < 0 || end < 0 || end <= start) return;

  // Only the spin depends on the pixel. Bake the disk positions and normalized weights
  // once rather than running a sin/cos pair for each edge tap in every PBR material.
  const disk = Array.from({ length: 16 }, (_, i) => {
    const r = Math.sqrt((i + .5) / 16), a = i * 2.39996323;
    return { x: r * Math.cos(a), y: r * Math.sin(a), weight: Math.exp(-2.25 * r * r) };
  });
  const sum = disk.reduce((total, tap) => total + tap.weight, 0);
  const taps = disk.map(({ x, y, weight }) =>
    `vec3(${x.toFixed(9)}, ${y.toFixed(9)}, ${(weight / sum).toFixed(9)})`).join(', ');
  const replacement = `#elif defined( SHADOWMAP_TYPE_PCF_SOFT )
			vec2 texelSize = vec2( 1.0 ) / shadowMapSize;
			if (shadowRadius < 0.0) {
				// Stable bilinear depth comparisons for medium quality or a crowded
				// battlefield. Four fetches, with no screen-space stipple or recompilation.
				vec2 pixel = shadowCoord.xy * shadowMapSize - 0.5;
				vec2 blend = fract(pixel);
				vec2 uv = (floor(pixel) + 0.5) * texelSize;
				float a = texture2DCompare(shadowMap, uv, shadowCoord.z);
				float b = texture2DCompare(shadowMap, uv + vec2(texelSize.x, 0.0), shadowCoord.z);
				float c = texture2DCompare(shadowMap, uv + vec2(0.0, texelSize.y), shadowCoord.z);
				float d = texture2DCompare(shadowMap, uv + texelSize, shadowCoord.z);
				shadow = mix(mix(a,b,blend.x), mix(c,d,blend.x), blend.y);
			} else {
			float ign = fract( 52.9829189 * fract( dot( gl_FragCoord.xy, vec2( 0.06711056, 0.00583715 ) ) ) );
			float spin = ign * 6.2831853;
			float radius = clamp( shadowRadius, 1.0, 4.0 );

			// Fast 5-tap perimeter + center probe skips filtering outside the penumbra band (~90% of pixels).
			vec2 probe = texelSize * ( radius * 1.05 );
			float c0 = cos( spin );
			float s0 = sin( spin );
			vec2 p0 = vec2( c0, s0 ) * probe;
			vec2 p1 = vec2( -s0, c0 ) * probe;
			float sSum = texture2DCompare( shadowMap, shadowCoord.xy, shadowCoord.z )
				+ texture2DCompare( shadowMap, shadowCoord.xy + p0, shadowCoord.z )
				+ texture2DCompare( shadowMap, shadowCoord.xy - p0, shadowCoord.z )
				+ texture2DCompare( shadowMap, shadowCoord.xy + p1, shadowCoord.z )
				+ texture2DCompare( shadowMap, shadowCoord.xy - p1, shadowCoord.z );

			if ( sSum <= 0.001 ) {
				shadow = 0.0;
			} else if ( sSum >= 4.999 ) {
				shadow = 1.0;
			} else {
				// 16-tap Gaussian-bell rotated Vogel disk: solid shadow core + silky smooth edge feather.
				float acc = 0.0;
				const vec3 disk[16] = vec3[16](${taps});
				mat2 rotateDisk = mat2(c0, s0, -s0, c0);
				for ( int i = 0; i < 16; i++ ) {
					vec2 offset = (rotateDisk * disk[i].xy) * radius * texelSize;
					acc += texture2DCompare( shadowMap, shadowCoord.xy + offset, shadowCoord.z ) * disk[i].z;
				}
				shadow = acc;
			}
			}
		`;

  THREE.ShaderChunk.shadowmap_pars_fragment = chunk.slice(0, start) + replacement + chunk.slice(end);
  installed = true;
}
