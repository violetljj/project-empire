import { parseArgs } from 'node:util';
import { syncDesktopAssets } from './pipeline.js';

const { values } = parseArgs({
  options: {
    only: { type: 'string' }, files: { type: 'string' }, validate: { type: 'boolean' }, force: { type: 'boolean' },
  },
});
const result = await syncDesktopAssets({
  files: values.files?.split(','),
  only: values.only ? new Set(values.only.split(',').map(id => id.trim())) : undefined,
  validate: values.validate,
  force: values.force,
});
if (result.failures.length) process.exitCode = 1;