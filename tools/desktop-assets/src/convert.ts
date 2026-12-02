import { parseArgs } from 'node:util';
import { readdir } from 'node:fs/promises';
import { join } from 'node:path';
import { syncDesktopMaterials } from './materials.js';
import { desktopAssets, syncDesktopAssets } from './pipeline.js';
import { isV2Model, syncV2Textures } from './v2-textures.js';

const { values } = parseArgs({
  options: {
    only: { type: 'string' }, files: { type: 'string' }, validate: { type: 'boolean' }, force: { type: 'boolean' },
    'materials-only': { type: 'boolean' }, 'models-only': { type: 'boolean' }, 'textures-only': { type: 'boolean' },
  },
});
if (values['textures-only']) {
  if (values['materials-only'] || values['models-only'] || values.only || values.files || values.validate) {
    throw new Error('--textures-only only accepts --force');
  }
  const directory = 'models/v2';
  const files = (await readdir(join(desktopAssets, directory)))
    .map(name => directory + '/' + name).filter(isV2Model).sort();
  await syncV2Textures(desktopAssets, desktopAssets, files, true, values.force);
} else if (values['materials-only']) {
  if (values['models-only'] || values.only || values.files || values.validate) {
    throw new Error('--materials-only only accepts --force');
  }
  await syncDesktopMaterials({ force: values.force });
} else {
  const result = await syncDesktopAssets({
    files: values.files?.split(','),
    only: values.only ? new Set(values.only.split(',').map(id => id.trim())) : undefined,
    validate: values.validate,
    force: values.force,
    materials: values['models-only'] ? false : undefined,
  });
  if (result.failures.length) process.exitCode = 1;
}
