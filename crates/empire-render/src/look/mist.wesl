
        // Inside Bevy's volumetric directional-light loop, after the phase
        // function. Use the same view ray and all of its original tap positions.
        @if(!DENSITY_TEXTURE && !ATMOSPHERE)
        if directional_light_count == 1u && step_count > 0u &&
                all(density_texture_offset == vec3<f32>(-7319.0)) {
            // A straight ray has monotone view depth. Only specialize if
            // both endpoints belong to one valid cascade; otherwise keep
            // the per-sample cascade selection and normal fallback below.
            let first_slice = get_cascade_index(0u, start_pos_view.z);
            let last_z = start_pos_view.z + Rd_view.z * f32(step_count - 1u) * step_size_world;
            if first_slice < (*light).num_cascades && first_slice == get_cascade_index(0u, last_z) {
                let layer = i32((*light).depth_texture_base_index + first_slice);
                let transmission = exp(-step_size_world * density_factor * (absorption + scattering));
                let incident = exp(-density_factor * bounding_radius * (absorption + scattering));
                let spectrum = fog_color * light_tint * incident * scattering * density_factor
                    * step_size_world * light_intensity * exposure;
                let radiance = (*light).color.rgb * phase * spectrum;

                // Begin affine taps
                // A directional cascade is an affine transform: project the
                // origin and one step vector, not every point on the ray.
                // Each sample is located by its own integer index (no drift).
                // Even at 32 steps 0.9^32 > 0.001, so we can issue four
                // independent PCF reads at once without missing an early exit.
                if step_count <= 32u && (step_count % 4u) == 0u && transmission >= 0.9 {
                    let matrix = (*light).cascades[first_slice].clip_from_world;
                    let start_clip = matrix * vec4(Ro_world + depth_offset, 1.0);
                    let step_clip = matrix * vec4(Rd_world * step_size_world, 0.0);
                    let to_uvz = vec3(0.5, -0.5, 1.0);
                    let uvz_start = start_clip.xyz * to_uvz + vec3(0.5, 0.5, 0.0);
                    let uvz_step = step_clip.xyz * to_uvz;
                    let uvz_end = uvz_start + uvz_step * f32(step_count - 1u);
                    // Only omit per-tap clipping if the entire segment is
                    // safely inside the map, including a roundoff guard.
                    if start_clip.w == 1.0 && step_clip.w == 0.0 &&
                            all(min(uvz_start, uvz_end) > vec3(0.0001)) &&
                            all(max(uvz_start, uvz_end) < vec3(0.9999)) {
                        var remaining = 1.0;
                        for (var i = 0u; i < step_count; i += 4u) {
                            let a = uvz_start + uvz_step * f32(i);
                            let b = uvz_start + uvz_step * f32(i + 1u);
                            let c = uvz_start + uvz_step * f32(i + 2u);
                            let d = uvz_start + uvz_step * f32(i + 3u);
                            let sa = sample_shadow_map_hardware(a.xy, a.z, layer);
                            let sb = sample_shadow_map_hardware(b.xy, b.z, layer);
                            let sc = sample_shadow_map_hardware(c.xy, c.z, layer);
                            let sd = sample_shadow_map_hardware(d.xy, d.z, layer);
                            // Keep the original attenuation and summation order.
                            remaining *= transmission;
                            accumulated_color += radiance * sa * remaining;
                            remaining *= transmission;
                            accumulated_color += radiance * sb * remaining;
                            remaining *= transmission;
                            accumulated_color += radiance * sc * remaining;
                            remaining *= transmission;
                            accumulated_color += radiance * sd * remaining;
                        }
                        return vec4(accumulated_color, 1.0 - remaining);
                    }
                }
                // End affine taps
                var through = 1.0;
                for (var tap = 0u; tap < step_count; tap += 1u) {
                    if through < 0.001 { break; }
                    through *= transmission;
                    let world = Ro_world + Rd_world * f32(tap) * step_size_world;
                    let uvz = world_to_directional_light_local(0u, first_slice, vec4(world + depth_offset, 1.0));
                    if uvz.w != 0.0 {
                        let sun = sample_shadow_map_hardware(uvz.xy, uvz.z, layer);
                        accumulated_color += radiance * sun * through;
                    }
                }
                return vec4(accumulated_color, 1.0 - through);
            }
        }
