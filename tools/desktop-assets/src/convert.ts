import { parseArgs } from 'node:util';
import { syncDesktopMaterials } from './materials.js';
import { syncDesktopAssets } from './pipeline.js';

const { values } = parseArgs({
  options: {
    only: { type: 'string' }, files: { type: 'string' }, validate: { type: 'boolean' }, force: { type: 'boolean' },
    'materials-only': { type: 'boolean' }, 'models-only': { type: 'boolean' },
  },
});
if (values['materials-only']) {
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
