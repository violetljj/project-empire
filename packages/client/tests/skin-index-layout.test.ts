import { expect, it } from 'vitest';
import { BufferAttribute, BufferGeometry, Float16BufferAttribute, InterleavedBuffer, InterleavedBufferAttribute, Vector4 } from 'three';
import { prepareSkinIndexLayout } from '../src/assets/skin-index-layout.js';

it('shares one float GPU layout while preserving every byte joint ID for skinning and CPU coat painting', () => {
  const ids = Uint8Array.from({ length: 256 }, (_, i) => i);
  const source = new BufferAttribute(ids, 4);
  const body = new BufferGeometry().setAttribute('skinIndex', source);
  const trim = new BufferGeometry().setAttribute('skinIndex', source);
  prepareSkinIndexLayout(body);
  prepareSkinIndexLayout(trim);
  prepareSkinIndexLayout(body);
  const joints = body.getAttribute('skinIndex');
  expect(joints).toBe(trim.getAttribute('skinIndex'));
  expect(joints).toBeInstanceOf(Float16BufferAttribute);
  expect(joints.array.byteLength).toBe(ids.byteLength * 2);
  const vector = new Vector4();
  for (let i = 0; i < joints.count; i++) {
    const expected = Array.from(ids.subarray(i * 4, i * 4 + 4));
    expect(vector.fromBufferAttribute(joints, i).toArray()).toEqual(expected);
    expect(expected.map((_, j) => joints.getComponent(i, j))).toEqual(expected);
  }
  joints.setComponent(0, 1, 241);
  expect(joints.getY(0)).toBe(241);
});

it('reads interleaved uint16 accessors by offset and stride and keeps large skeleton IDs exact', () => {
  const input = new Uint16Array([99, 1, 2048, 2049, 65535, 77, 99, 0, 3, 2, 1, 77]);
  const geometry = new BufferGeometry().setAttribute('skinIndex', new InterleavedBufferAttribute(new InterleavedBuffer(input, 6), 4, 1));
  prepareSkinIndexLayout(geometry);
  const joints = geometry.getAttribute('skinIndex');
  expect(joints.array).toBeInstanceOf(Float32Array);
  expect(Array.from(joints.array)).toEqual([1, 2048, 2049, 65535, 0, 3, 2, 1]);
  prepareSkinIndexLayout(geometry);
  expect(geometry.getAttribute('skinIndex')).toBe(joints);
});
