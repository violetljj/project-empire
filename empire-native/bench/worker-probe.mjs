// This body is injected only into the measured historical Web Worker.
// Controllers receive the original PlayerView and return the original command array.
export function observeLiveWorld(engine, onStep) {
  const seats = [];
  const clock = [];
  for (const [playerId, controller] of engine.aiControllers) {
    const seat = { playerId, difficulty: controller.difficulty, decisions: 0, proposed: 0 };
    seats.push(seat);
    const decide = controller.decide;
    controller.decide = function(view) {
      const commands = decide.call(this, view);
      seat.decisions++;
      seat.proposed += commands.length;
      return commands;
    };
  }
  const step = engine.step;
  const startTick = engine.tick;
  engine.step = function(commands) {
    const begin = performance.now();
    step.call(this, commands);
    clock.push({tick:this.tick, beginMs:begin, endMs:performance.now()});
    onStep(this.tick);
  };
  return () => ({startTick, endTick:engine.tick, stateHash:engine.computeStateHash(), seats, clock});
}
