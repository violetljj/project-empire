import type { IStorageAdapter } from '@empire/contracts';

const STORE = 'items';

export class BrowserStorageAdapter implements IStorageAdapter {
  private database?: Promise<IDBDatabase | null>;
  private readonly memory = new Map<string, string | null>();

  private keyOf(namespace: string, key: string): string {
    return `empire:${namespace}:${key}`;
  }

  private open(): Promise<IDBDatabase | null> {
    return this.database ??= new Promise(resolve => {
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
    if (this.memory.has(flat)) return this.memory.get(flat) ?? null;
    // Local storage contains legacy entries and any writes which fell back
    // after an IndexedDB write failed. Remove that copy after a committed write.
    try {
      const local = globalThis.localStorage?.getItem(flat);
      if (local != null) return local;
    } catch { /* Storage may be denied by the browser. */ }
    return (await this.run<string | undefined>('readonly', store => store.get([namespace, key])))?.value ?? null;
  }

  async setItem(namespace: string, key: string, value: string): Promise<void> {
    const flat = this.keyOf(namespace, key);
    if (await this.run('readwrite', store => store.put(value, [namespace, key]))) {
      this.memory.delete(flat);
      try { globalThis.localStorage?.removeItem(flat); } catch { /* IndexedDB has committed the write. */ }
      return;
    }
    try {
      const local = globalThis.localStorage;
      if (local) {
        local.setItem(flat, value);
        this.memory.delete(flat);
        return;
      }
    } catch { /* Keep the entry available in this tab. */ }
    this.memory.set(flat, value);
  }

  /** Commit the checkpoint and its library row together, or keep the previous pair. */
  async writeCheckpoint(
    key: string, recordNamespace: string, record: string, indexNamespace: string, summary: string,
  ): Promise<boolean> {
    const committed = await this.run('readwrite', store => {
      store.put(record, [recordNamespace, key]);
      return store.put(summary, [indexNamespace, key]);
    });
    return committed !== undefined;
  }

  async deleteItem(namespace: string, key: string): Promise<void> {
    const flat = this.keyOf(namespace, key);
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
