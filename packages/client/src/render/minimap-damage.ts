/** Dirty cells in CSS pixels. Horizontal runs map to exact device-pixel copies at any DPR. */
export class MinimapDamage {
  private width = 0;
  private height = 0;
  private columns = 0;
  private cells = new Uint8Array();
  private readonly cell = 12;
  any = false;

  resize(width: number, height: number): void {
    this.width = width;
    this.height = height;
    this.columns = Math.ceil(width / this.cell);
    this.cells = new Uint8Array(this.columns * Math.ceil(height / this.cell));
    this.any = false;
  }

  clear(): void {
    if (this.any) this.cells.fill(0);
    this.any = false;
  }

  include(other: MinimapDamage): void {
    if (!other.any) return;
    for (let i = 0; i < this.cells.length; i++) {
      if (other.cells[i]) this.cells[i] = 1;
    }
    this.any = true;
  }

  around(x: number, y: number, radius: number, write = true): boolean {
    const x0 = Math.max(0, Math.floor((x - radius) / this.cell));
    const x1 = Math.min(this.columns - 1, Math.floor((x + radius) / this.cell));
    const y0 = Math.max(0, Math.floor((y - radius) / this.cell));
    const y1 = Math.min(this.cells.length / this.columns - 1, Math.floor((y + radius) / this.cell));
    for (let row = y0; row <= y1; row++) for (let col = x0; col <= x1; col++) {
      const i = row * this.columns + col;
      if (write) { this.cells[i] = 1; this.any = true; }
      else if (this.cells[i]) return true;
    }
    return false;
  }

  line(x: number, y: number, x1: number, y1: number): void {
    // A long diagonal frustum edge should dirty a narrow ribbon, not its bounding box.
    const steps = Math.max(1, Math.ceil(Math.max(Math.abs(x1 - x), Math.abs(y1 - y)) / this.cell));
    for (let i = 0; i <= steps; i++)
      this.around(x + (x1 - x) * i / steps, y + (y1 - y) * i / steps, this.cell / 2 + 2);
  }

  private runs(visit: (x0: number, y0: number, x1: number, y1: number) => void): void {
    if (!this.any) return;
    for (let i = 0; i < this.cells.length;) {
      if (!this.cells[i]) { i++; continue; }
      const row = Math.floor(i / this.columns), start = i;
      const end = (row + 1) * this.columns;
      while (i < end && this.cells[i]) i++;
      visit((start % this.columns) * this.cell, row * this.cell,
        Math.min(this.width, (i - row * this.columns) * this.cell), Math.min(this.height, (row + 1) * this.cell));
    }
  }

  copy(ctx: CanvasRenderingContext2D, source: HTMLCanvasElement): void {
    const dx = source.width / this.width, dy = source.height / this.height;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    this.runs((x0, y0, x1, y1) => {
      const x = Math.round(x0 * dx), y = Math.round(y0 * dy);
      const w = Math.round(x1 * dx) - x, h = Math.round(y1 * dy) - y;
      if (w && h) ctx.drawImage(source, x, y, w, h, x, y, w, h);
    });
  }

  clip(ctx: CanvasRenderingContext2D): void {
    const dx = ctx.canvas.width / this.width, dy = ctx.canvas.height / this.height;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.beginPath();
    this.runs((x0, y0, x1, y1) => {
      const x = Math.round(x0 * dx), y = Math.round(y0 * dy);
      ctx.rect(x, y, Math.round(x1 * dx) - x, Math.round(y1 * dy) - y);
    });
    ctx.clip();
  }
}
