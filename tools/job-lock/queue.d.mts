export interface JobLease {
  directory: string;
  id: string;
  ownerPid: number;
  exclusive: boolean;
  /** Pre-resource leases do not carry these fields. */
  resource?: 'compile' | 'sim' | 'gpu' | 'light' | 'shared' | 'exclusive';
  threads?: number;
  waitMs?: number;
}

export function inheritedLease(): JobLease | null;
export function requireLease(exclusive?: boolean): Promise<JobLease>;
export function requireExclusiveLease(): Promise<JobLease>;
