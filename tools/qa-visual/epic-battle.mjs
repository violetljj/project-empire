// Centre the real camera via the minimap and the player's wheel handler.
export async function frameEpicBattle(page) {
  const point = await page.evaluate(() => {
    const battle = window.__empireQaBattlefield;
    if (battle?.scenarioId !== 'epic_late_war') throw new Error('Expected epic_late_war worker, got ' + (battle?.scenarioId ?? 'main'));
    const { width, height, bridges = [] } = battle.map;
    if (bridges.length !== 2) throw new Error('Expected two battle bridges, got ' + bridges.length);
    const tileX = (bridges[0].startTileX + bridges[0].endTileX + bridges[1].startTileX + bridges[1].endTileX) / 4 + 0.5;
    const tileY = (bridges[0].startTileY + bridges[0].endTileY + bridges[1].startTileY + bridges[1].endTileY) / 4 + 0.5;
    const minimap = document.querySelector('#minimap-canvas'), rect = minimap.getBoundingClientRect();
    const scale = Math.min(rect.width / width, rect.height / height);
    const x = rect.left + (rect.width - scale * width) / 2 + tileX * scale;
    const y = rect.top + (rect.height - scale * height) / 2 + tileY * scale;
    if (document.elementFromPoint(x, y) !== minimap) throw new Error('Battle bridge minimap point is covered');
    return { x, y, tileX, tileY, pointerX: innerWidth / 2, pointerY: innerHeight / 2 };
  });
  await page.clickAt(point.x, point.y);
  await page.move(point.pointerX, point.pointerY);
  await page.evaluate(async () => {
    const canvas = document.querySelector('#game-canvas');
    for (let i = 0; i < 32; i++) canvas.dispatchEvent(new WheelEvent('wheel', { deltaY: 100, bubbles: true, cancelable: true }));
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    const world = window.__empireQaWorldScene?.();
    if (!world) throw new Error('Missing the epic battle world after centring its bridges');
    const started = performance.now();
    while (performance.now() - started < 500 || world.userData.visibleUnitCount < 350) {
      if (performance.now() - started >= 4_000) throw new Error(`Bridge view contains only ${world.userData.visibleUnitCount} opening units`);
      await new Promise(requestAnimationFrame);
    }
  });
  return { tileX: point.tileX, tileY: point.tileY };
}
