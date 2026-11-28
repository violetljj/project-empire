import { DataUtils, Float16BufferAttribute, Float32BufferAttribute, type BufferAttribute, type BufferGeometry,
  type InterleavedBufferAttribute } from 'three';

const converted = new WeakMap<BufferAttribute | InterleavedBufferAttribute, BufferAttribute>();

// Three r175 decodes half floats in getX/Y/Z/W, but not in its generic component
// API, which is also used by the CPU to identify joints when painting horse coats.
class HalfJointAttribute extends Float16BufferAttribute {
  override getComponent(index: number, component: number): number {
    return DataUtils.fromHalfFloat(this.array[index * this.itemSize + component]!);
  }

  override setComponent(index: number, component: number, value: number): void {
    this.array[index * this.itemSize + component] = DataUtils.toHalfFloat(value);
  }
}

/** Match the vec4 layout Three links for skinIndex. An integer GPU input makes ANGLE
 * compile a second vertex shader synchronously on the first draw of every material variant. */
export function prepareSkinIndexLayout(geometry: BufferGeometry): void {
  const source = geometry.getAttribute('skinIndex');
  if (!source || source.normalized || 'isFloat16BufferAttribute' in source) return;
  const bytes = source.array instanceof Uint8Array;
  if (!bytes && !(source.array instanceof Uint16Array)) return;
  let layout = converted.get(source);
  if (!layout) {
    // Half floats represent every byte exactly; float32 also preserves every uint16 joint ID.
    const length = source.count * 4;
    layout = bytes ? new HalfJointAttribute(length, 4) : new Float32BufferAttribute(length, 4);
    for (let i = 0; i < source.count; i++) {
      layout.setXYZW(i, source.getX(i), source.getY(i), source.getZ(i), source.getW(i));
    }
    converted.set(source, layout);
  }
  geometry.setAttribute('skinIndex', layout);
}
