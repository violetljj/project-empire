/**
 * Cross-platform storage boundary:
 * - Web client implements IndexedDBStorageAdapter
 * - Future Tauri desktop app implements NativeFsStorageAdapter
 */
export interface IStorageAdapter {
  getItem(namespace: string, key: string): Promise<string | null>;
  setItem(namespace: string, key: string, value: string): Promise<void>;
  deleteItem(namespace: string, key: string): Promise<void>;
  listKeys(namespace: string): Promise<string[]>;
}
