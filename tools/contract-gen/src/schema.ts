import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { z, type ZodTypeAny, type ZodTypeDef } from 'zod';
import { ignoreOverride, zodToJsonSchema } from 'zod-to-json-schema';
import * as primitives from '../../../packages/contracts/src/primitives.js';
import * as content from '../../../packages/contracts/src/content.js';
import * as mechanics from '../../../packages/contracts/src/mechanics.js';
import * as commands from '../../../packages/contracts/src/commands.js';
import * as snapshot from '../../../packages/contracts/src/snapshot.js';
import * as map from '../../../packages/contracts/src/map.js';
import * as skeleton from '../../../packages/contracts/src/skeleton.js';
import * as ai from '../../../packages/contracts/src/ai.js';
import * as assets from '../../../packages/contracts/src/assets.js';
import * as multiplayer from '../../../packages/contracts/src/multiplayer.js';

const modules = { primitives, content, mechanics, commands, snapshot, map, skeleton, ai, assets, multiplayer };
export const maximumFogState = primitives.FogState.VISIBLE;

export type ModuleName = keyof typeof modules;
export type Scalar = string | number | boolean | null;

export interface JsonSchema {
  readonly $ref?: string;
  readonly type?: string | readonly string[];
  readonly const?: Scalar;
  readonly enum?: readonly Scalar[];
  readonly default?: unknown;
  readonly properties?: Record<string, JsonSchema>;
  readonly required?: readonly string[];
  readonly items?: JsonSchema | readonly JsonSchema[];
  readonly additionalProperties?: boolean | JsonSchema;
  readonly propertyNames?: JsonSchema;
  readonly patternProperties?: Record<string, JsonSchema>;
  readonly anyOf?: readonly JsonSchema[];
  readonly oneOf?: readonly JsonSchema[];
  readonly allOf?: readonly JsonSchema[];
  readonly 'x-rust-flatten'?: string;
  readonly 'x-zod-optional'?: true;
  readonly 'x-uint8array-json'?: true;
}

export interface SchemaCatalog {
  readonly $schema: string;
  readonly $comment: string;
  readonly definitions: Record<string, JsonSchema>;
}

export function exportSchema() {
  const groups = new Map<string, ModuleName>();
  const publicNames = new Map<ZodTypeDef, string>();
  const definitions: Record<string, ZodTypeAny> = {};
  const source = createHash('sha256');
  for (const [group, exports] of Object.entries(modules)) {
    const filename = new URL('../../../packages/contracts/src/' + group + '.ts', import.meta.url);
    source.update(group).update('\0').update(readFileSync(filename, 'utf8').replaceAll('\r\n', '\n'));
    for (const [name, value] of Object.entries(exports)) {
      if (!name.endsWith('Schema') || !(value instanceof z.ZodType)) {
        continue;
      }
      const type = name.slice(0, -'Schema'.length);
      if (definitions[type]) {
        throw new Error('Duplicate exported Zod schema ' + type);
      }
      definitions[type] = value;
      groups.set(type, group as ModuleName);
      publicNames.set(value._def, type);
    }
  }

  const sourceHash = source.digest('hex');
  const fogGrid = snapshot.RenderSnapshotSchema.innerType().shape.fogGrid;
  const exported = zodToJsonSchema(z.object({}), {
    definitions,
    $refStrategy: 'none',
    override(def, _refs, _seen, forceResolution) {
      if (def === fogGrid._def && fogGrid.safeParse(Uint8Array.of(0)).success && !fogGrid.safeParse([0]).success) {
        // A worker transports Uint8Array directly. JSON.stringify writes its indexed object form.
        return Object.assign({
          type: 'object' as const,
          patternProperties: { '^(0|[1-9][0-9]*)$': { type: 'integer' as const, minimum: 0, maximum: maximumFogState } },
          additionalProperties: false,
        }, { 'x-uint8array-json': true });
      }
      const name = publicNames.get(def);
      // A reused property can have a different outer optional/default wrapper.
      // Reference only exported schema identities, never a different property's annotations.
      return name && !forceResolution ? { $ref: '#/definitions/' + name } : ignoreOverride;
    },
    postProcess(json, def) {
      if (json && 'typeName' in def && def.typeName === z.ZodFirstPartyTypeKind.ZodOptional) {
        // An outer optional schema wins over an inner default, as in NetRoomConfig.partial().
        return Object.assign({}, json, { 'x-zod-optional': true });
      }
      return json;
    },
  });
  const exportedDefinitions = exported.definitions as Record<string, JsonSchema>;
  const [base, metadata] = exportedDefinitions.LockstepCommand?.allOf ?? [];
  const commands = exportedDefinitions.SimCommand?.anyOf;
  if (base?.$ref !== '#/definitions/SimCommand' || !metadata?.properties || !commands?.length) {
    throw new Error('Expected the lockstep command to extend SimCommand with wire metadata');
  }
  // SimCommand variants close their object shape. Extend each before validating the flat wire object.
  exportedDefinitions.LockstepCommand = {
    'x-rust-flatten': base.$ref,
    properties: metadata.properties,
    required: metadata.required,
    anyOf: commands.map(command => ({
      ...command,
      properties: { ...command.properties, ...metadata.properties },
    })),
  };
  const catalog: SchemaCatalog = {
    $schema: 'http://json-schema.org/draft-07/schema#',
    $comment: 'Source SHA-256 ' + sourceHash,
    definitions: exportedDefinitions,
  };
  return { catalog, groups, sourceHash };
}

export const wireConstants = {
  LOCKSTEP_PROTOCOL_VERSION: multiplayer.LOCKSTEP_PROTOCOL_VERSION,
  LOCKSTEP_TURN_TICKS: multiplayer.LOCKSTEP_TURN_TICKS,
  LOCKSTEP_PIPELINE_DEPTH: multiplayer.LOCKSTEP_PIPELINE_DEPTH,
  SIM_TICK_MS: primitives.SIM_TICK_MS,
  SIM_TPS: primitives.SIM_TPS,
  REPLAY_SIMULATION_VERSION: commands.REPLAY_SIMULATION_VERSION,
  DESKTOP_REPLAY_SIMULATION_VERSION: commands.DESKTOP_REPLAY_SIMULATION_VERSION,
};
