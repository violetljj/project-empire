// The settlement tells us where our trading cart is, not where it will go.
// Stamp its observed positions only. In particular never join them through
// unseen terrain, or promote a change of cargo to a payment.
import { delivered } from './city-streets.js';
import { ticksPerSecond } from './race-reading.js';

function recentReceipt(prev, state) {
  if (!prev) return;
  const paid = state.harvest?.lastTrip;
  // A trade stamped during tick n can first reach the HUD at tick n+1.
  // Also remember receipts visible at selection time so we don't replay them.
  const fresh = paid?.cart === prev.id && paid.tick !== prev.seenPayment
    && paid.tick >= prev.tick && paid.tick <= state.tick
    && (paid.amount > 0 || paid.bonusFood > 0);
  const receipt = fresh ? paid : prev.receipt;
  if (!receipt || state.tick - receipt.tick >= 4 * prev.tps) return;
  const market = state.settlement.markets?.find(m => m[0] === receipt.home);
  if (!market) return;
  const x = market[1] / 1000, y = market[2] / 1000;
  if (fresh) return { tick: paid.tick, home: paid.home, x, y, label: '+' + delivered(paid) };
  if (x === receipt.x && y === receipt.y) return receipt;
}

export function caravanTrace(prev, state) {
  const cart = state?.settlement?.caravan;
  if (!cart || state.review || state.observing || state.outcome || state.defeated || state.matchEnded) return;
  const { id, loaded } = cart;
  const { playerId, tick, selection } = state;
  const selected = selection?.length === 1 && selection[0];
  if (!selected || selected.ownerId !== playerId || selected.entityId !== id) return;
  const site = state.settlement.carts?.find(c => c[0] === id);
  if (!site) return;
  const x = site[1] / 1000, y = site[2] / 1000, tps = ticksPerSecond(state);
  if (prev && (prev.id !== id || prev.playerId !== playerId || tps !== prev.tps ||
      tick < prev.tick || tick - prev.tick > 2 * tps)) prev = undefined;
  let trail = prev?.trail ?? [];
  const last = trail.at(-1);
  if (!last || last.loaded !== loaded || Math.hypot(x - last.x, y - last.y) >= 2) {
    trail = trail.slice(-23);
    trail.push({ x, y, loaded });
  }
  // Face the way the cart actually moved on the diamond chart.
  const dx = prev ? x - prev.x - (y - prev.y) : 0;
  const facing = Math.sign(dx) || prev?.facing || 1;
  const paid = state.harvest?.lastTrip;
  const seenPayment = paid?.cart === id ? paid.tick : undefined;
  return { id, playerId, tick, tps, x, y, loaded, facing, trail, seenPayment, receipt: recentReceipt(prev, state) };
}

const dot = (ctx, x, y, radius) => {
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, 2 * Math.PI);
  ctx.stroke();
  ctx.fill();
};

function cartStamp(ctx, ink, cart) {
  ctx.scale(cart.facing, 1);
  ctx.strokeStyle = ink('night');
  ctx.fillStyle = cart.loaded ? ink('gold') : ink('ink');
  ctx.lineWidth = 2.5;
  ctx.lineJoin = 'round';
  dot(ctx, 0, 0, 2);
  ctx.translate(0, -10);
  ctx.beginPath();
  ctx.moveTo(-8, -1);
  ctx.lineTo(5, -1);
  ctx.lineTo(9, -3);
  ctx.lineTo(6, 2);
  ctx.lineTo(-7, 2);
  ctx.closePath();
  ctx.stroke();
  ctx.fill();
  if (cart.loaded) {
    ctx.lineWidth = 1.7;
    for (const [x, y] of [[-5, -6], [0, -6], [-2.5, -10]]) {
      ctx.strokeRect(x, y, 4, 4);
      ctx.fillRect(x, y, 4, 4);
    }
  }
  dot(ctx, -4.5, 4, 1.7);
  dot(ctx, 4, 4, 1.7);
}

function visible({ x, y }, map, fog, past = false) {
  if (!(x >= 0 && y >= 0 && x < map.w && y < map.h)) return false;
  const tile = fog[Math.floor(y) * map.w + Math.floor(x)];
  return tile === '2' || (past && tile === '1');
}

function upright(ctx, { x, y }, scale) {
  ctx.save();
  ctx.translate(x * scale, y * scale);
  ctx.rotate(-Math.PI / 4);
  ctx.scale(1, 5 / 3);
}

// Lay the track under units and flags. Thin nearby stamps at small map
// scales so dots remain discrete even on the short axis of the diamond.
export function plotTrack(ctx, ink, cart, scale, map, fog) {
  if (!cart || !visible(cart, map, fog)) return;
  // Returning along the same road should show the new cargo, not an
  // outbound mark painted on top. Keep the most recent stamp in each gap.
  const placed = [cart];
  for (let i = cart.trail.length - 1; i >= 0; i--) {
    const p = cart.trail[i];
    if (!visible(p, map, fog, true) || placed.some(({ x, y }) => {
      const dx = x - p.x, dy = y - p.y;
      return ((dx - dy) ** 2 + (.6 * (dx + dy)) ** 2) * scale ** 2 < 2 * 5 ** 2;
    })) continue;
    placed.push(p);
    upright(ctx, p, scale);
    ctx.strokeStyle = ink('night', .85);
    ctx.fillStyle = ink(p.loaded ? 'gold' : 'ink');
    ctx.lineWidth = 1.5;
    if (p.loaded) {
      ctx.rotate(Math.PI / 4);
      ctx.strokeRect(-1.3, -1.3, 2.6, 2.6);
      ctx.fillRect(-1.3, -1.3, 2.6, 2.6);
    } else dot(ctx, 0, 0, 1);
    ctx.restore();
  }
}

export function plotCaravan(ctx, ink, cart, scale, map, fog) {
  if (!cart || !visible(cart, map, fog)) return;
  upright(ctx, cart, scale);
  cartStamp(ctx, ink, cart);
  ctx.restore();
  if (cart.receipt && visible(cart.receipt, map, fog)) {
    upright(ctx, cart.receipt, scale);
    ctx.fillStyle = ink('gold');
    ctx.strokeStyle = ink('night');
    ctx.lineJoin = 'round';
    ctx.lineWidth = 3;
    ctx.font = 'bold 12px "Microsoft YaHei", sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    // The receipt normally sits beneath the market. Clamp its projected
    // corners to the chart; clipping even one digit changes the amount.
    const { label, x, y } = cart.receipt;
    const half = (ctx.measureText(label).width / 2 + 2 + 9 * 5 / 3) * Math.SQRT1_2;
    const inset = (p, size) => Math.max(half, Math.min(size * scale - half, p * scale + 14)) - p * scale;
    const dx = inset(x, map.w), dy = inset(y, map.h);
    const u = (dx - dy) * Math.SQRT1_2, v = .6 * (dx + dy) * Math.SQRT1_2;
    ctx.strokeText(label, u, v);
    ctx.fillText(label, u, v);
    ctx.restore();
  }
}
