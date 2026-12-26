export function queueJob(
  name: string,
  command: string[],
  options?: {
    cwd?: string;
    env?: NodeJS.ProcessEnv;
    exclusive?: boolean;
    resource?: 'compile' | 'sim' | 'gpu' | 'light';
    threads?: number;
    /** For a sim child which reads and honors its actual thread lease. */
    minThreads?: number;
    /** A long sim leaving two slots for small foreground jobs. */
    background?: boolean;
    outputs?: string[];
  },
): Promise<number>;
