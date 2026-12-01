import { runValidator } from '../../../tools/asset-validator/src/cli.ts';
import { parseArgs } from 'node:util';
import { validateVats } from './vat-bounds.mjs';

const args = process.argv.slice(2);
const models = await runValidator(args);
const { values } = parseArgs({ args, strict: false, allowPositionals: true, options: {
  only: { type: 'string', multiple: true }, quiet: { type: 'boolean', short: 'q' },
} });
const ids = new Set(values.only?.flatMap(value => value.split(',').map(id => id.trim())));
process.exitCode = Math.max(models, await validateVats(ids, values.quiet));
