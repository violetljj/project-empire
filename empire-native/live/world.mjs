import { createReplayWorld, currentSimulation } from '@history/setup';

// The save records ordinary AI orders alongside human inputs. Feed only the human
// seats' inputs. Each AI must regenerate its own orders from its fog-filtered view.
export class LiveWorld {
  constructor(recording) {
    const registry = new currentSimulation.ContentRegistry([currentSimulation.BASE_CONTENT_PACK]);
    this.engine = createReplayWorld(recording, registry, currentSimulation, undefined, true, new Map());
    const humans = new Set(recording.players.filter(p => !p.isAI).map(p => p.playerId));
    this.inputs = new Map();
    for (const {tick, commands} of recording.commandLog) {
      const inputs = commands.filter(cmd => humans.has(cmd.playerId));
      if (inputs.length) this.inputs.set(tick, [...(this.inputs.get(tick) ?? []), ...inputs]);
    }
    this.aiDecisions = recording.players.map(() => 0);
    this.aiCommands = recording.players.map(() => 0);
    // Seat 0 hands control to the grandmaster AI during dispatch at tick 0.
    // Instrument new controllers as well as the five installed by the constructor.
    const controllers = this.engine.aiControllers;
    const observed = new WeakSet();
    const observe = (seat, controller) => {
      if (observed.has(controller)) return;
      observed.add(controller);
      const decide = controller.decide.bind(controller);
      controller.decide = view => {
        const commands = decide(view);
        this.aiDecisions[seat]++;
        this.aiCommands[seat] += commands.length;
        return commands;
      };
    };
    for (const [seat, controller] of controllers) observe(seat, controller);
    const originalSet = controllers.set.bind(controllers);
    controllers.set = (seat, controller) => {
      observe(seat, controller);
      return originalSet(seat, controller);
    };
  }

  step() {
    this.engine.step(this.inputs.get(this.engine.tick));
  }

  status() {
    const {engine} = this;
    const result = engine.officialResult ?? null;
    return {tick:engine.tick, aiDecisions:this.aiDecisions, aiCommands:this.aiCommands,
      worldEntities:engine.entities.size, finished:result !== null, winner:result?.winnerTeam ?? null, result};
  }
}
