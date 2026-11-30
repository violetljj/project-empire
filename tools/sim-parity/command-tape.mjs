/** Capture the orders applied by the TS engine, including regenerated deputy orders. */
export function commandTape(engine, observeDecision) {
  const commandLog = [];
  const deputy = [];
  const advance = engine.step.bind(engine);
  const install = engine.setAIController.bind(engine);
  engine.setAIController = (playerId, controller) => install(playerId, {
    id: controller.id,
    difficulty: controller.difficulty,
    shouldDecide: (tick, seat) => controller.shouldDecide?.(tick, seat) ?? true,
    decide: view => {
      const proposed = controller.decide(view);
      observeDecision?.(controller.id, view, proposed);
      const player = engine.players.get(playerId);
      if (player.autopilotEnabled) {
        if (player.autopilotMode && player.autopilotMode !== 'full' && !player.isAI) {
          throw new Error('The tape requires full-mode human autopilot');
        }
        deputy.push(...proposed.filter(order => order.playerId === playerId
          && order.type !== 'set_player_autopilot' && !order.type.startsWith('debug_')));
      }
      return proposed;
    },
  });
  for (const [playerId, controller] of engine.aiControllers) engine.setAIController(playerId, controller);
  return {
    commandLog,
    step(external) {
      const tick = engine.tick;
      deputy.length = 0;
      advance(external);
      const last = engine.state.commandLog.at(-1);
      const applied = last?.tick === tick ? last.commands : [];
      if (applied.length || deputy.length) commandLog.push({ tick, commands: [...applied, ...structuredClone(deputy)] });
    },
  };
}
