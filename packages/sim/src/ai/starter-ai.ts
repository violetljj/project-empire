import { HierarchicalAIController } from './hierarchical-ai.js';

/** Keep existing engine and client construction sites, including the legacy controller ID. */
export class StarterAIController extends HierarchicalAIController {
  override readonly id = 'starter_ai';
}
