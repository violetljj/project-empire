export function cargoEnvironment(checkout: string, inherited?: NodeJS.ProcessEnv): NodeJS.ProcessEnv;
export function cargoEnvironmentForCheckout(
  project: { primary: string; checkout: string },
  inherited: NodeJS.ProcessEnv,
  isolate?: (env: NodeJS.ProcessEnv, target: string, checkout: string) => void,
): NodeJS.ProcessEnv;
