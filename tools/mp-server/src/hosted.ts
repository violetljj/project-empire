// Only the dedicated relay opens the friends database. Embedded and development
// relays have neither this web origin nor any persistent player records.
import { Friends } from './friends.js';
import { createHostedServer } from './server.js';

let friends: Friends | undefined;
try { friends = new Friends('friends.sqlite'); }
catch { console.error('Friends database unavailable. Running the game relay only.'); }
const server = createHostedServer(friends);

server.listen(8787, '127.0.0.1').then(() => {
  const close = () => { void server.close(); };
  process.once('SIGTERM', close);
  process.once('SIGINT', close);
}).catch(() => {
  friends?.close();
  console.error('Unable to start Project Empire relay on the local loopback port.');
  process.exitCode = 1;
});
