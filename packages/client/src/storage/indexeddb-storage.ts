import type { IStorageAdapter } from '@empire/contracts';

/**
 * Browser storage adapter implementing IStorageAdapter (localStorage fallback + async API).
 * Swappable with NativeFsStorageAdapter when packaged via Tauri in M5.
 */
export class BrowserStorageAdapter implements IStorageAdapter {
  private keyOf(namespace: string, key: string): string {
    return `empire:${namespace}:${key}`;
  }

  async getItem(namespace: string, key: string): Promise<string | null> {
    return window.localStorage.getItem(this.keyOf(namespace, key));
  }

  async setItem(namespace: string, key: string, value: string): Promise<void> {
    window.localStorage.setItem(this.keyOf(namespace, key), value);
  }

  async deleteItem(namespace: string, key: string): Promise<void> {
    window.localStorage.removeItem(this.keyOf(namespace, key));
  }

  async listKeys(namespace: string): Promise<string[]> {
    const prefix = `empire:${namespace}:`;
    const out: string[] = [];
    for (let i = 0; i < window.localStorage.length; i++) {
      const k = window.localStorage.key(i);
      if (k && k.startsWith(prefix)) out.push(k.slice(prefix.length));
    }
    return out;
  }
}
