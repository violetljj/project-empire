import { availableParallelism } from 'node:os';
import { defineConfig } from 'vitest/config';

export const TEST_FILES = ['packages/*/tests/**/*.test.ts', 'tools/*/tests/**/*.test.ts'];

export default defineConfig({
  test: {
    include: TEST_FILES,
    environment: 'node',
    globals: false,
    // Full and slow suites launch their own arena workers and time real map generation.
    // Leave CPU time for those children as well as the Vitest workers.
    maxWorkers: Math.max(1, Math.min(5, Math.floor(availableParallelism() / 3))),
  },
});
