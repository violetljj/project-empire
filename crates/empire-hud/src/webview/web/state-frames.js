// Every patch is relative to the last complete status, never to a previous
// patch. Top-level values are immutable snapshots: a new list replaces all
// old entries, and an explicit null is different from a field going away.
export function stateFrames(send) {
  let reference, pending = false;
  function listen() {
    reference = null;
    if (pending) return;
    pending = true;
    send({ type: 'state_stream' });
  }
  function read(packet) {
    if (packet.type === 'state') {
      pending = false;
      reference = packet;
      return packet;
    }
    const [tick, changed, removed] = packet.diff;
    if (!reference || reference.tick !== tick) {
      listen();
      return null;
    }
    const current = { ...reference, ...changed };
    for (const name of removed) delete current[name];
    return current;
  }
  return { listen, read };
}
