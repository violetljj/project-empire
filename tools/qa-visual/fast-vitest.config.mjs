import { defineConfig, mergeConfig } from 'vitest/config';
import base from '../../vitest.config.ts';

// Match full suite/test names. Long simulations remain part of the normal test run.
const quickChecks = [
  '@empire/math determinism',
  '@empire/data ContentRegistry',
  'civilization production rules',
  'siege and defensive fire',
  'monks and relics',
  'computes armor-class counter damage',
  'gathers diagonally adjacent',
  'produces identical decisions when only unobserved enemy locations differ',
  'separates gate permissions',
  'cuts a traversable three-tile corridor',
];

export default mergeConfig(base, defineConfig({
  test: {
    pool: 'threads',
    poolOptions: { threads: { singleThread: true } },
    testNamePattern: new RegExp(quickChecks.join('|')),
  },
}));
