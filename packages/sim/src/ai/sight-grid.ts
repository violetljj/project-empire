import type { Vec2i } from '@empire/contracts';
import { milliToTile } from '@empire/math';

const discs: number[][] = [];

/** One generation per observation. Each row covers exactly the integer tile
 * centers that satisfy dx² + dy² <= radius², including both endpoints. */
export class SightGrid {
  private cells = new Uint32Array(0);
  private width = 0;
  private height = 0;
  private generation = 0;

  begin(width: number, height: number): void {
    if (width !== this.width || height !== this.height) {
      this.width = width;
      this.height = height;
      this.cells = new Uint32Array(width * height);
    }
    this.generation = (this.generation + 1) >>> 0;
    if (!this.generation) {
      this.cells.fill(0);
      this.generation = 1;
    }
  }

  paint(x: number, y: number, radius: number): void {
    let rows = discs[radius];
    if (!rows) {
      rows = [];
      let dx = radius;
      for (let dy = 0; dy <= radius; dy++) {
        while (dx * dx + dy * dy > radius * radius) dx--;
        rows.push(dx);
      }
      discs[radius] = rows;
    }
    const end = Math.min(this.height - 1, y + radius);
    for (let row = Math.max(0, y - radius); row <= end; row++) {
      const half = rows[Math.abs(row - y)]!;
      const left = Math.max(0, x - half), right = Math.min(this.width - 1, x + half);
      if (left <= right) this.cells.fill(this.generation, row * this.width + left, row * this.width + right + 1);
    }
  }

  sees(point: Vec2i): boolean {
    const x = milliToTile(point.x), y = milliToTile(point.y);
    return x >= 0 && x < this.width && y >= 0 && y < this.height && this.cells[y * this.width + x] === this.generation;
  }
}
