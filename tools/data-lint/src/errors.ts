/** Zod also validates the base pack during module loading, before a registry exists. */
export function errorMessages(error: unknown): string[] {
  if (error instanceof Error && 'issues' in error && Array.isArray(error.issues)) {
    return error.issues.map((issue: { path: (number | string)[]; message: string }) =>
      `${issue.path.join('.')} — ${issue.message}`);
  }
  return [error instanceof Error ? error.message : String(error)];
}
