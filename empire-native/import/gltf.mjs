import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { createRequire, Module } from 'node:module';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const clientRequire = createRequire(new URL('../../packages/client/package.json', import.meta.url));
export const T = await import(pathToFileURL(clientRequire.resolve('three')).href.replace(/three\.cjs$/, 'three.module.js'));
const { GLTFLoader } = await import(pathToFileURL(clientRequire.resolve('three/examples/jsm/loaders/GLTFLoader.js')));

// Use the frozen browser fixture's Draco decoder and the client's version of GLTFLoader.
// Node has no Web Workers. This adapter runs the same decode calls synchronously.
export async function createDecoder(directory) {
  const filename = join(directory, 'draco_wasm_wrapper.js');
  const lib = new Module(filename);
  lib._compile(await readFile(filename, 'utf8'), filename);
  const api = await lib.exports({ wasmBinary: await readFile(join(directory, 'draco_decoder.wasm')) });
  const types = { Float32Array: api.DT_FLOAT32, Uint8Array: api.DT_UINT8, Int8Array: api.DT_INT8,
    Uint16Array: api.DT_UINT16, Int16Array: api.DT_INT16, Uint32Array: api.DT_UINT32, Int32Array: api.DT_INT32 };
  function copy(Type, length, fill) {
    const size = length * Type.BYTES_PER_ELEMENT;
    const ptr = api._malloc(size);
    try {
      if (!fill(size, ptr)) throw new Error('Draco attribute/index decoding failed');
      return new Type(api.HEAPU8.buffer, ptr, length).slice();
    } finally { api._free(ptr); }
  }
  return {
    preload() {},
    decodeDracoFile(input, done, ids, formats, _space, fail) {
      const decoder = new api.Decoder(), mesh = new api.Mesh();
      try {
        const status = decoder.DecodeArrayToMesh(new Int8Array(input), input.byteLength, mesh);
        if (!status.ok()) throw new Error(status.error_msg());
        const result = new T.BufferGeometry();
        for (const [field, id] of Object.entries(ids)) {
          const attr = decoder.GetAttributeByUniqueId(mesh, id), components = attr.num_components();
          const type = formats[field];
          const values = copy(globalThis[type], mesh.num_points() * components, (size, ptr) =>
            decoder.GetAttributeDataArrayForAllPoints(mesh, attr, types[type], size, ptr));
          result.setAttribute(field, new T.BufferAttribute(values, components));
        }
        const indices = copy(Uint32Array, mesh.num_faces() * 3, (bytes, ptr) => decoder.GetTrianglesUInt32Array(mesh, bytes, ptr));
        result.setIndex(new T.BufferAttribute(indices, 1));
        done(result);
      } catch (err) { fail(err); }
      finally { api.destroy(mesh); api.destroy(decoder); }
    },
  };
}

export async function loadModel(filename, decoder) {
  const bytes = await readFile(filename), jsonLength = bytes.readUInt32LE(12);
  const json = JSON.parse(bytes.toString('utf8', 20, 20 + jsonLength));
  const binary = bytes.subarray(28 + jsonLength);
  // Extract authored image/material data separately. Supply GLTFLoader with identical
  // nodes, geometry, armatures and animation, without asking Node for an HTML image.
  const sceneDoc = { ...json, materials: (json.materials ?? []).map(({name, doubleSided}) => ({name, doubleSided})),
    textures: [], images: [], samplers: [] };
  const doc = Buffer.from(JSON.stringify(sceneDoc)), padded = (doc.length + 3) & ~3;
  const buffer = Buffer.alloc(28 + padded + binary.length);
  bytes.copy(buffer, 0, 0, 20);
  buffer.writeUInt32LE(buffer.length, 8);
  buffer.writeUInt32LE(padded, 12);
  buffer.fill(32, 20, 20 + padded);
  doc.copy(buffer, 20);
  buffer.writeUInt32LE(binary.length, 20 + padded);
  buffer.writeUInt32LE(0x004e4942, 24 + padded);
  binary.copy(buffer, 28 + padded);
  const gltf = await new GLTFLoader().setDRACOLoader(decoder).parseAsync(
    buffer.buffer.slice(buffer.byteOffset, buffer.byteOffset + buffer.byteLength), '');
  gltf.scene.updateMatrixWorld(true);
  return { gltf, json, binary, digest: createHash('sha256').update(bytes).digest('hex') };
}
