import type { IStorageAdapter } from '@empire/contracts';

const STORE = 'items';
// A durable fallback may replace a row already present in IDB. Link the
// replacement to precisely that older row so the next IDB commit takes priority.
const FALLBACK = 'empire:fallback:1:';

function checkpointRow(text: string): { recordKey?: string; savedAt?: number } | undefined {
  try { return JSON.parse(text) ?? undefined; } catch { return undefined; }
}

export class BrowserStorageAdapter implements IStorageAdapter {
  private database?: Promise<IDBDatabase | null>;
  private readonly memory = new Map<string, string | null>();
  private readonly pendingCheckpoints = new Map<string, { body: string; base: string | null; savedAt?: number }>();

  private keyOf(namespace: string, key: string): string {
    return `empire:${namespace}:${key}`;
  }

  private open(): Promise<IDBDatabase | null> {
    return this.database ??= new Promise<IDBDatabase | null>(resolve => {
      try {
        if (!globalThis.indexedDB) { resolve(null); return; }
        const request = globalThis.indexedDB.open('project-empire', 1);
        let blocked = false;
        request.onupgradeneeded = () => request.result.createObjectStore(STORE);
        request.onerror = () => resolve(null);
        request.onblocked = () => { blocked = true; resolve(null); };
        request.onsuccess = () => {
          const db = request.result;
          if (blocked) { db.close(); return; }
          db.onversionchange = () => { db.close(); this.database = undefined; };
          resolve(db);
        };
      } catch { resolve(null); }
    }).then(db => {
      if (!db) this.database = undefined;
      return db;
    });
  }

  private async run<T>(
    mode: IDBTransactionMode, operation: (store: IDBObjectStore) => IDBRequest<T>,
  ): Promise<{ value: T } | undefined> {
    const db = await this.open();
    if (!db) return;
    try {
      return await new Promise<{ value: T } | undefined>(resolve => {
        const transaction = db.transaction(STORE, mode);
        transaction.onabort = () => resolve(undefined);
        try {
          const request = operation(transaction.objectStore(STORE));
          transaction.oncomplete = () => resolve({ value: request.result });
        } catch {
          transaction.abort();
        }
      });
    } catch { return undefined; }
  }

  async getItem(namespace: string, key: string): Promise<string | null> {
    const flat = this.keyOf(namespace, key);
    const pending = this.pendingCheckpoints.get(flat);
    if (pending) {
      // A worker/tab can commit a fresh generation while this tab holds a
      // quota fallback. Keep the pending pair while its durable base is unchanged.
      const durable = await this.getPersistentItem(namespace, key);
      if (this.pendingCheckpoints.get(flat) !== pending) return this.getItem(namespace, key);
      if (durable !== null) {
        const row = checkpointRow(durable);
        const version = row?.recordKey ?? durable;
        // When storage was entirely inaccessible, a returning older save is still the fallback's base.
        const older = pending.base === null && row?.savedAt !== undefined && pending.savedAt !== undefined && row.savedAt < pending.savedAt;
        if (older) pending.base = version;
        if (version !== pending.base) {
          this.pendingCheckpoints.delete(flat);
          this.memory.delete(pending.body);
          this.memory.delete(flat);
          return durable;
        }
      }
    }
    if (this.memory.has(flat)) return this.memory.get(flat) ?? null;
    return this.getPersistentItem(namespace, key);
  }

  async getPersistentItem(namespace: string, key: string): Promise<string | null> {
    const flat = this.keyOf(namespace, key);
    const db = await this.run<string | undefined>('readonly', store => store.get([namespace, key]));
    try {
      const local = globalThis.localStorage?.getItem(flat);
      if (local?.startsWith(FALLBACK)) {
        const [base, value, stagedBody]: [string | null, string, string?] = JSON.parse(local.slice(FALLBACK.length));
        if (db?.value == null || db.value === base) return value;
        if (stagedBody) this.clearLocal(stagedBody);
      } else if (db?.value == null) return local ?? null;
      // A worker cannot access localStorage when it commits to IDB. Remove its stale copy on access.
      if (local != null && db?.value != null) globalThis.localStorage.removeItem(flat);
    } catch { /* Storage may be denied by the browser. */ }
    return db?.value ?? null;
  }

  private async fallbackValue(namespace: string, key: string, value: string, stagedBody?: string): Promise<string> {
    const db = await this.run<string | undefined>('readonly', store => store.get([namespace, key]));
    return db?.value == null && !stagedBody ? value : FALLBACK + JSON.stringify([db?.value ?? null, value, stagedBody]);
  }

  private clearLocal(flat: string): void {
    try { globalThis.localStorage?.removeItem(flat); } catch { /* Storage may be denied. */ }
  }

  async setItem(namespace: string, key: string, value: string): Promise<void> {
    const flat = this.keyOf(namespace, key);
    if (await this.run('readwrite', store => store.put(value, [namespace, key]))) {
      this.memory.delete(flat);
      this.clearLocal(flat);
      return;
    }
    try {
      const local = globalThis.localStorage;
      if (local) {
        local.setItem(flat, await this.fallbackValue(namespace, key, value));
        this.memory.delete(flat);
        return;
      }
    } catch { /* Keep the entry available in this tab. */ }
    this.memory.set(flat, value);
  }

  /** IDB commits both writes atomically. In localStorage a fresh body is staged
   * before publishing its index pointer; quota failure keeps the old durable slot. */
  async writeCheckpoint(
    key: string, recordNamespace: string, record: string, indexNamespace: string, summary: string,
    bodyKey = key, previousBody?: string,
  ): Promise<boolean> {
    const committed = await this.run('readwrite', store => {
      if (bodyKey !== key) {
        // The database may still point to an older generation than a quota
        // fallback in localStorage. Retire the actual IDB body in this transaction.
        const old = store.get([indexNamespace, key]);
        old.onsuccess = () => {
          if (typeof old.result !== 'string') return;
          const priorKey = checkpointRow(old.result)?.recordKey ?? key;
          if (priorKey !== bodyKey) store.delete([recordNamespace, priorKey]);
        };
      }
      store.put(record, [recordNamespace, bodyKey]);
      return store.put(summary, [indexNamespace, key]);
    });
    const body = this.keyOf(recordNamespace, bodyKey), index = this.keyOf(indexNamespace, key);
    if (committed) {
      this.clearLocal(body);
      this.clearLocal(index);
    } else {
      try {
        const local = globalThis.localStorage;
        if (!local) throw new Error('No localStorage');
        const indexValue = await this.fallbackValue(indexNamespace, key, summary, body);
        const bodyValue = await this.fallbackValue(recordNamespace, bodyKey, record);
        const prior = local.getItem(body);
        local.setItem(body, bodyValue);
        try { local.setItem(index, indexValue); }
        catch (error) {
          if (prior === null) local.removeItem(body);
          else local.setItem(body, prior);
          throw error;
        }
      } catch {
        const prior = await this.getPersistentItem(indexNamespace, key);
        this.pendingCheckpoints.set(index, { body, base: prior === null ? null : checkpointRow(prior)?.recordKey ?? prior,
          savedAt: checkpointRow(summary)?.savedAt });
        this.memory.set(body, record);
        this.memory.set(index, summary);
        return false;
      }
    }
    if (previousBody && previousBody !== bodyKey) this.clearLocal(this.keyOf(recordNamespace, previousBody));
    this.pendingCheckpoints.delete(index);
    this.memory.delete(body);
    this.memory.delete(index);
    return true;
  }

  setVolatile(namespace: string, key: string, value: string): void { this.memory.set(this.keyOf(namespace, key), value); }
  forgetVolatile(namespace: string, key: string): void { this.memory.delete(this.keyOf(namespace, key)); }

  async deleteItem(namespace: string, key: string): Promise<void> {
    const flat = this.keyOf(namespace, key);
    this.pendingCheckpoints.delete(flat);
    const removed = await this.run('readwrite', store => store.delete([namespace, key]));
    let failed = false;
    try { globalThis.localStorage?.removeItem(flat); } catch { failed = true; }
    if (!failed && (removed || !(await this.open()))) this.memory.delete(flat);
    else this.memory.set(flat, null);
  }

  async listKeys(namespace: string): Promise<string[]> {
    const result = await this.run('readonly', store => store.getAllKeys(
      IDBKeyRange.bound([namespace], [namespace, []]),
    ));
    const keys = new Set<string>();
    for (const key of result?.value ?? []) if (Array.isArray(key) && typeof key[1] === 'string') keys.add(key[1]);
    const prefix = this.keyOf(namespace, '');
    try {
      const local = globalThis.localStorage;
      for (let i = 0; local && i < local.length; i++) {
        const key = local.key(i);
        if (key?.startsWith(prefix)) keys.add(key.slice(prefix.length));
      }
    } catch { /* IndexedDB or tab storage may still be available. */ }
    for (const [key, value] of this.memory) {
      if (!key.startsWith(prefix)) continue;
      const item = key.slice(prefix.length);
      if (value === null) keys.delete(item);
      else keys.add(item);
    }
    return [...keys];
  }

  isVolatile(namespace: string, key: string): boolean {
    return this.memory.has(this.keyOf(namespace, key));
  }
}
