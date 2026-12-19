export function queueJob(
  name: string,
  command: string[],
  options?: {
    cwd?: string;
    env?: NodeJS.ProcessEnv;
    exclusive?: boolean;
    resource?: 'compile' | 'sim' | 'gpu' | 'light';
    threads?: number;
    outputs?: string[];
  },
): Promise<number>;
