import { isUtf8 } from 'node:buffer';

// Bound per-peer allocation before accepting a declared frame or appending a fragment.
export const MAX_MESSAGE_BYTES = 1024 * 1024;

export class FrameError extends Error {
  constructor(readonly closeCode: number) {
    super(`WebSocket close ${closeCode}`);
  }
}

export function encodeFrame(opcode: number, body: Buffer | string): Buffer {
  const length = typeof body === 'string' ? Buffer.byteLength(body) : body.length;
  const offset = length < 126 ? 2 : length <= 0xffff ? 4 : 10;
  const frame = Buffer.allocUnsafe(offset + length);
  frame[0] = 0x80 | opcode;
  if (offset === 2) frame[1] = length;
  else if (offset === 4) {
    frame[1] = 126;
    frame.writeUInt16BE(length, 2);
  } else {
    frame[1] = 127;
    frame.writeBigUInt64BE(BigInt(length), 2);
  }
  // Encode UTF-8 straight into the frame, including large reconnect snapshots.
  if (typeof body === 'string') frame.write(body, offset);
  else body.copy(frame, offset);
  return frame;
}

function readText(bytes: Buffer): string {
  if (!isUtf8(bytes)) throw new FrameError(1007);
  return bytes.toString('utf8');
}

function validateClose(body: Buffer): void {
  if (body.length === 0) return;
  if (body.length === 1) throw new FrameError(1002);
  const code = body.readUInt16BE(0);
  if (code < 1000 || code >= 5000 || (code >= 1015 && code < 3000) ||
      code === 1004 || code === 1005 || code === 1006) throw new FrameError(1002);
  if (!isUtf8(body.subarray(2))) throw new FrameError(1007);
}

interface Frame {
  opcode: number;
  final: boolean;
  body: Buffer;
  received: number;
}

/** Consume arbitrary TCP chunks. A split header or payload never requires replaying earlier bytes. */
export class ClientFrameReader {
  private readonly header = Buffer.allocUnsafe(14);
  private filled = 0;
  private headerSize = 2;
  private frame?: Frame;
  private fragments?: Buffer;
  private textLength = 0;

  constructor(
    private readonly onText: (text: string) => void,
    private readonly onPing: (body: Buffer) => void,
    private readonly onClose: (body: Buffer) => void,
    private readonly onPong?: (body: Buffer) => void,
  ) {}

  receive(bytes: Buffer): void {
    let cursor = 0;
    while (cursor < bytes.length) {
      if (!this.frame) {
        const count = Math.min(this.headerSize - this.filled, bytes.length - cursor);
        bytes.copy(this.header, this.filled, cursor, cursor + count);
        this.filled += count;
        cursor += count;
        if (this.filled < this.headerSize) return;
        if (this.headerSize === 2) {
          if ((this.header[0]! & 0x70) || !(this.header[1]! & 0x80)) throw new FrameError(1002);
          const size = this.header[1]! & 0x7f;
          this.headerSize = 6 + (size === 127 ? 8 : size === 126 ? 2 : 0);
          continue;
        }
        this.frame = this.beginFrame();
      }
      const { body, received } = this.frame;
      const count = Math.min(body.length - received, bytes.length - cursor);
      const mask = this.headerSize - 4;
      for (let i = 0; i < count; i++) {
        body[received + i] = bytes[cursor + i]! ^ this.header[mask + ((received + i) & 3)]!;
      }
      cursor += count;
      this.frame.received += count;
      if (this.frame.received < body.length) return;
      const finished = this.frame;
      this.frame = undefined;
      this.filled = 0;
      this.headerSize = 2;
      if (!this.finishFrame(finished)) return;
    }
  }

  private beginFrame(): Frame {
    const final = Boolean(this.header[0]! & 0x80);
    const opcode = this.header[0]! & 0x0f;
    let length = this.header[1]! & 0x7f;
    if (![0, 1, 2, 8, 9, 10].includes(opcode) || (opcode >= 8 && (!final || length > 125))) {
      throw new FrameError(1002);
    }
    if (length === 126) {
      length = this.header.readUInt16BE(2);
      if (length < 126) throw new FrameError(1002);
    } else if (length === 127) {
      const wide = this.header.readBigUInt64BE(2);
      if (wide <= 0xffffn || (wide >> 63n)) throw new FrameError(1002);
      if (wide > BigInt(MAX_MESSAGE_BYTES)) throw new FrameError(1009);
      length = Number(wide);
    }
    if (opcode < 8) {
      if ((opcode === 0) !== (this.fragments !== undefined)) throw new FrameError(1002);
      if (opcode === 2) throw new FrameError(1003);
      if (this.textLength + length > MAX_MESSAGE_BYTES) throw new FrameError(1009);
    }
    return { opcode, final, body: Buffer.allocUnsafe(length), received: 0 };
  }

  private finishFrame({ opcode, final, body }: Frame): boolean {
    if (opcode === 8) {
      validateClose(body);
      this.onClose(body);
      return false;
    }
    if (opcode === 9) this.onPing(body);
    if (opcode === 10) this.onPong?.(body);
    if (opcode >= 8) return true;
    if (opcode === 1 && final) {
      this.onText(readText(body));
      return true;
    }
    const size = this.textLength + body.length;
    if (!this.fragments || this.fragments.length < size) {
      const capacity = Math.min(MAX_MESSAGE_BYTES, Math.max(size, (this.fragments?.length ?? 64) * 2));
      const next = Buffer.allocUnsafe(capacity);
      this.fragments?.copy(next, 0, 0, this.textLength);
      this.fragments = next;
    }
    body.copy(this.fragments, this.textLength);
    this.textLength = size;
    if (final) {
      const text = readText(this.fragments.subarray(0, size));
      this.fragments = undefined;
      this.textLength = 0;
      this.onText(text);
    }
    return true;
  }
}
