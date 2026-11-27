import { defineConfig } from 'vitest/config';
import base from './vitest.config.ts';
import { SLOW_TEST_FILES } from './vitest.fast.config.ts';

export default defineConfig({
  ...base,
  test: {
    ...base.test,
    include: SLOW_TEST_FILES,
  },
});
