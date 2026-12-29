import { randomInt } from 'node:crypto';
import { DatabaseSync } from 'node:sqlite';

export interface Profile { id: string; name: string }
export type Edit = 'add' | 'approve' | 'decline' | 'withdraw' | 'remove';
export class FriendError extends Error {}

// One row per unordered pair. Approval only changes a flag, so the relationship
// cannot be written for one player but not the other if the service stops.
export class FriendsStore {
  private readonly db: DatabaseSync;

  constructor(file: string) {
    this.db = new DatabaseSync(file);
    try {
      this.db.exec(`
        PRAGMA foreign_keys = ON;
        CREATE TABLE IF NOT EXISTS players (
          id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL UNIQUE, name TEXT NOT NULL
        ) STRICT;
        CREATE TABLE IF NOT EXISTS contacts (
          sender TEXT NOT NULL REFERENCES players(id),
          recipient TEXT NOT NULL REFERENCES players(id),
          accepted INTEGER NOT NULL DEFAULT 0 CHECK(accepted IN (0,1)),
          PRIMARY KEY(sender, recipient), CHECK(sender <> recipient)
        ) STRICT;
        CREATE INDEX IF NOT EXISTS received ON contacts(recipient);
        CREATE UNIQUE INDEX IF NOT EXISTS one_pair
          ON contacts(min(sender, recipient), max(sender, recipient));
      `);
    } catch (error) {
      this.db.close();
      throw error;
    }
  }

  close() {
    if (this.db.isOpen) this.db.close();
  }

  identify(fingerprint: string, name: string): Profile {
    const existing = this.db.prepare('SELECT id, name FROM players WHERE fingerprint=?').get(fingerprint);
    if (existing) return { id: String(existing.id), name: String(existing.name) };
    if (Number(this.db.prepare('SELECT COUNT(*) AS n FROM players').get()?.n) >= 10000)
      throw new FriendError('好友服务暂不接受新玩家。');
    let id: string;
    do { id = String(randomInt(1_000_000_000, 10_000_000_000)); }
    while (this.db.prepare('SELECT 1 FROM players WHERE id=?').get(id));
    this.db.prepare('INSERT INTO players VALUES (?,?,?)').run(id, fingerprint, name);
    return { id, name };
  }

  rename(id: string, name: string) {
    this.db.prepare('UPDATE players SET name=? WHERE id=?').run(name, id);
  }

  contacts(id: string) {
    const friends: Profile[] = [], incoming: Profile[] = [], outgoing: Profile[] = [];
    const rows = this.db.prepare(`
      SELECT p.id, p.name, c.sender, c.accepted FROM contacts c
      JOIN players p ON p.id = CASE WHEN c.sender=? THEN c.recipient ELSE c.sender END
      WHERE c.sender=? OR c.recipient=? ORDER BY p.id`).all(id, id, id);
    for (const row of rows) {
      const list = row.accepted ? friends : row.sender === id ? outgoing : incoming;
      list.push({ id: String(row.id), name: String(row.name) });
    }
    return { friends, incoming, outgoing };
  }

  private edge(a: string, b: string) {
    return this.db.prepare(`SELECT sender, accepted FROM contacts
      WHERE (sender=? AND recipient=?) OR (sender=? AND recipient=?)`).get(a, b, b, a);
  }

  friends(a: string, b: string) {
    return this.edge(a, b)?.accepted === 1;
  }

  edit(action: Edit, me: string, other: string) {
    if (me === other) throw new FriendError('不能添加自己。');
    const edge = this.edge(me, other);
    if (action === 'add') {
      if (edge?.accepted) throw new FriendError('你们已经是好友。');
      if (edge) throw new FriendError(edge.sender === me ? '已提交申请，等待同意。' : '对方已发来申请，请先确认。');
      if (!this.db.prepare('SELECT 1 FROM players WHERE id=?').get(other))
        throw new FriendError('未找到该玩家，请核对好友编号。');
      if (this.contacts(me).outgoing.length >= 24 || this.contacts(other).incoming.length >= 24)
        throw new FriendError('待处理的好友申请已满。');
      this.db.prepare('INSERT INTO contacts(sender, recipient) VALUES (?,?)').run(me, other);
      return;
    }
    // Only the requester can withdraw. Only the recipient can approve or
    // decline. Both parties can remove a friendship once it is accepted.
    const allowed = edge && (edge.accepted ? action === 'remove' :
      edge.sender === me ? action === 'withdraw' : action === 'approve' || action === 'decline');
    if (!allowed)
      throw new FriendError('这条好友关系或申请已失效。');
    if (action === 'approve') {
      if (this.contacts(me).friends.length >= 64 || this.contacts(other).friends.length >= 64)
        throw new FriendError('好友数量已达上限。');
      this.db.prepare('UPDATE contacts SET accepted=1 WHERE sender=? AND recipient=?').run(other, me);
    } else {
      this.db.prepare(`DELETE FROM contacts WHERE (sender=? AND recipient=?) OR
        (sender=? AND recipient=?)`).run(me, other, other, me);
    }
  }
}
