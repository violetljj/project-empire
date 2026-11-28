/** Dirty cells in CSS pixels, coalesced into exact device-pixel rectangles. */
export class MinimapDamage {
  private width = 0;
  private height = 0;
  private columns = 0;
  private cells = new Uint8Array();
  private readonly marked: number[] = [];
  private readonly rectangles: number[] = [];
  private previousRow = new Int32Array();
  private currentRow = new Int32Array();
  private built = false;
  any = false;

  constructor(private readonly cell = 12) {}

  resize(width: number, height: number): void {
    this.width = width;
    this.height = height;
    this.columns = Math.ceil(width / this.cell);
    this.cells = new Uint8Array(this.columns * Math.ceil(height / this.cell));
    this.previousRow = new Int32Array(this.columns);
    this.currentRow = new Int32Array(this.columns);
    this.marked.length = 0;
    this.built = false;
    this.any = false;
  }

  clear(): void {
    for (const i of this.marked) this.cells[i] = 0;
    this.marked.length = 0;
    this.built = false;
    this.any = false;
  }

  include(other: MinimapDamage): void {
    for (const i of other.marked) this.mark(i);
  }

  private mark(i: number): void {
    if (this.cells[i]) return;
    this.cells[i] = 1;
    this.marked.push(i);
    this.any = true;
    this.built = false;
  }

  forEachCell(visit: (index: number) => void): void {
    for (const i of this.marked) visit(i);
  }

  around(x: number, y: number, radius: number, write = true, covered?: number[]): boolean {
    const x0 = Math.max(0, Math.floor((x - radius) / this.cell));
    const x1 = Math.min(this.columns - 1, Math.floor((x + radius) / this.cell));
    const y0 = Math.max(0, Math.floor((y - radius) / this.cell));
    const y1 = Math.min(this.cells.length / this.columns - 1, Math.floor((y + radius) / this.cell));
    for (let row = y0; row <= y1; row++) for (let col = x0; col <= x1; col++) {
      const i = row * this.columns + col;
      if (covered) covered.push(i);
      else if (write) this.mark(i);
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
    if (!this.built) this.buildRectangles();
    const r = this.rectangles;
    for (let i = 0; i < r.length; i += 4) visit(r[i]!, r[i + 1]!, r[i + 2]!, r[i + 3]!);
  }

  private buildRectangles(): void {
    const r = this.rectangles;
    r.length = 0;
    let previous = this.previousRow, current = this.currentRow;
    previous.fill(-1);
    let lastRow = -1;
    for (let i = 0; i < this.cells.length;) {
      if (!this.cells[i]) { i++; continue; }
      const row = Math.floor(i / this.columns), start = i;
      const end = (row + 1) * this.columns;
      while (i < end && this.cells[i]) i++;
      if (row !== lastRow) {
        [previous, current] = [current, previous];
        current.fill(-1);
        if (row !== lastRow + 1 || lastRow === -1) previous.fill(-1);
        lastRow = row;
      }
      const col = start % this.columns, right = Math.min(this.width, (i - row * this.columns) * this.cell);
      const bottom = Math.min(this.height, (row + 1) * this.cell), prior = previous[col]!;
      if (prior >= 0 && r[prior + 2] === right) {
        r[prior + 3] = bottom;
        current[col] = prior;
      } else {
        current[col] = r.length;
        r.push(col * this.cell, row * this.cell, right, bottom);
      }
    }
    this.built = true;
  }

  copy(ctx: CanvasRenderingContext2D, source: HTMLCanvasElement): void {
    if (!this.any) return;
    if (!this.built) this.buildRectangles();
    if (this.rectangles.length >= 32) {
      // Fragmented changes are cheaper as one copy under an integer-aligned clip.
      ctx.save();
      this.clip(ctx);
      ctx.drawImage(source, 0, 0);
      ctx.restore();
      return;
    }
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
