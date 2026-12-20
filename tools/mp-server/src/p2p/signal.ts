// The temporary WSS endpoint routes signalling, not game traffic. Keep the
// invitation secret out of this URL and authenticate the SDP fingerprints
// and ICE addresses end-to-end, including which side originated each message.
import { createCipheriv, createDecipheriv, createHash, randomBytes } from 'node:crypto';
import { isIP } from 'node:net';

export function signalPath(key: string) {
  return '/ice/' + createHash('sha256').update('empire-ice-v1:' + key).digest('hex');
}

export function signalling(key: string, guest: boolean) {
  if (!/^[0-9a-f]{32}$/.test(key)) throw new Error('invalid invitation');
  const secret = Buffer.from(key, 'hex');
  const direction = (fromGuest: boolean) => Buffer.from(fromGuest ? 'empire/1/join' : 'empire/1/host');
  return {
    seal(value: object) {
      const nonce = randomBytes(12);
      const box = createCipheriv('aes-128-gcm', secret, nonce);
      box.setAAD(direction(guest));
      const body = box.update(JSON.stringify(value));
      return Buffer.concat([nonce, body, box.final(), box.getAuthTag()]).toString('base64');
    },
    open(text: string): unknown {
      if (text.length > 24_576) throw new Error('signal too long');
      const bytes = Buffer.from(text, 'base64');
      const box = createDecipheriv('aes-128-gcm', secret, bytes.subarray(0, 12));
      box.setAAD(direction(!guest));
      box.setAuthTag(bytes.subarray(-16));
      const body = box.update(bytes.subarray(12, -16));
      return JSON.parse(Buffer.concat([body, box.final()]).toString('utf8'));
    },
  };
}

// No DNS lookups, TCP, privileged ports, multicast, or loopback targets from a remote
// description. Candidates are exchanged separately, never via embedded SDP lines.
export function candidateAllowed(value: string): boolean {
  if (value.length > 512 || /[\r\n\0]/.test(value)) return false;
  const match = /^(?:a=)?candidate:\S+ 1 udp \d+ (\S+) (\d+) typ (?:host|srflx|prflx)(?: |$)/i.exec(value);
  if (!match || Number(match[2]) < 1024 || Number(match[2]) > 65535) return false;
  const ip = match[1]!;
  if (isIP(ip) === 4) {
    const [a, b] = ip.split('.').map(Number);
    return !!a && a !== 127 && a < 224 && !(a === 169 && b === 254) && !ip.endsWith('.255');
  }
  return isIP(ip) === 6 && !ip.includes('%') && /^(?:[23][0-9a-f]{3}|f[cd][0-9a-f]{2}):/i.test(ip);
}
