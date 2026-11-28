import type * as THREE from 'three';

/** Three r175 links in compile(), but reflects uniforms and attributes on the
 * first draw. Poll each actual program, including both sides of transparent meshes. */
export class LinkedProgramWarmup {
  private readonly pending = new Set<THREE.WebGLProgram>();
  private readonly parallel: KHR_parallel_shader_compile | null;
  private frame?: number;
  private idle?: number;

  constructor(private readonly gl: WebGLRenderingContext | WebGL2RenderingContext) {
    this.parallel = gl.getExtension('KHR_parallel_shader_compile');
  }

  enqueue(programs: readonly THREE.WebGLProgram[], first: number): void {
    if (!this.parallel) return; // No nonblocking readiness query on this driver.
    for (let i = first; i < programs.length; i++) this.pending.add(programs[i]!);
    this.schedule();
  }

  private schedule(): void {
    if (!this.pending.size || this.frame !== undefined || this.idle !== undefined) return;
    this.frame = requestAnimationFrame(() => {
      this.frame = undefined;
      if (typeof requestIdleCallback === 'function') {
        this.idle = requestIdleCallback(deadline => {
          this.idle = undefined;
          if (deadline.timeRemaining() >= 1 || deadline.didTimeout) this.visit();
          this.schedule();
        }, { timeout: 60 });
      } else {
        this.visit();
        this.schedule();
      }
    });
  }

  private visit(): void {
    for (const program of this.pending) {
      if (!program.program) { this.pending.delete(program); continue; } // disposed before first use
      if (!this.gl.getProgramParameter(program.program, this.parallel!.COMPLETION_STATUS_KHR)) continue;
      this.pending.delete(program);
      // Includes Three's normal error diagnostics. Once linked, do at most one
      // reflection per frame rather than charging the whole wave to one draw.
      program.getUniforms();
      break;
    }
  }

  dispose(): void {
    if (this.frame !== undefined) cancelAnimationFrame(this.frame);
    if (this.idle !== undefined) cancelIdleCallback(this.idle);
    this.pending.clear();
  }
}
