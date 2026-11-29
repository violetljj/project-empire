import type * as THREE from 'three';

const reflected = new WeakSet<THREE.WebGLProgram>();

export function reflectLinkedProgram(gl: WebGLRenderingContext | WebGL2RenderingContext,
  parallel: KHR_parallel_shader_compile | null, program: THREE.WebGLProgram): boolean {
  if (!program.program || reflected.has(program)) return true;
  if (parallel && !gl.getProgramParameter(program.program, parallel.COMPLETION_STATUS_KHR)) return false;
  // Three initializes both the uniform and attribute caches on this first access.
  program.getUniforms();
  reflected.add(program);
  return true;
}

/** Three r175 links in compile(), but reflects uniforms and attributes on the
 * first draw. Poll each actual program, including both sides of transparent meshes. */
export class LinkedProgramWarmup {
  private readonly pending = new Set<THREE.WebGLProgram>();
  private readonly lost = new WeakSet<THREE.WebGLProgram>();
  private readonly parallel: KHR_parallel_shader_compile | null;
  private frame?: number;
  private idle?: number;

  constructor(private readonly gl: WebGLRenderingContext | WebGL2RenderingContext) {
    this.parallel = gl.getExtension('KHR_parallel_shader_compile');
  }

  get canPoll(): boolean { return this.parallel !== null; }

  enqueue(programs: Iterable<THREE.WebGLProgram>, first = 0): void {
    if (!this.parallel) return; // No nonblocking readiness query on this driver.
    let index = 0;
    for (const program of programs) {
      if (index++ >= first && program.program && !reflected.has(program) && !this.lost.has(program)) this.pending.add(program);
    }
    this.schedule();
  }

  ready(programs: Set<THREE.WebGLProgram>): boolean {
    if (this.gl.isContextLost?.()) {
      this.discardContextPrograms();
      return false;
    }
    for (const program of programs) if (!program.program || reflected.has(program) || this.lost.has(program)) programs.delete(program);
    return programs.size === 0;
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
    if (this.gl.isContextLost?.()) { this.discardContextPrograms(); return; }
    for (const program of this.pending) {
      if (!program.program || reflected.has(program)) { this.pending.delete(program); continue; }
      if (!reflectLinkedProgram(this.gl, this.parallel, program)) continue;
      this.pending.delete(program);
      // Reflect at most one completed program per idle slice.
      break;
    }
  }

  private discardContextPrograms(): void {
    for (const program of this.pending) this.lost.add(program);
    this.pending.clear();
  }

  dispose(): void {
    if (this.frame !== undefined) cancelAnimationFrame(this.frame);
    if (this.idle !== undefined) cancelIdleCallback(this.idle);
    this.pending.clear();
  }
}
