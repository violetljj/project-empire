export function queueJob(
  name: string,
  command: string[],
  options?: { cwd?: string; exclusive?: boolean },
): Promise<number>;
