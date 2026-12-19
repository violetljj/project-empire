type DesktopStatus = { file: string; error: string } | {
  file: string; scope: 'full' | 'focused'; passed: boolean; count: number; total: number;
  failedScenes: string[]; recordedAt: string; commit: string | null; dirty: boolean | null;
  binary: string | null; freshness: string; seconds: number | null; minFps: number | null;
};
export function readDesktopStatus(root: string): Promise<{ full: DesktopStatus | null; focused: DesktopStatus | null }>;
export function formatDesktopStatus(report: DesktopStatus | null): string;
