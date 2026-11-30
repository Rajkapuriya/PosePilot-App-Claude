process.env.EXPO_PUBLIC_API_URL = 'http://api.test';

// MMKV is a native (Nitro) module; tests use an in-memory stand-in with the same surface we use.
jest.mock('react-native-mmkv', () => ({
  createMMKV: () => {
    const data = new Map<string, string | number | boolean>();
    return {
      set: (key: string, value: string | number | boolean) => data.set(key, value),
      getString: (key: string) => {
        const v = data.get(key);
        return typeof v === 'string' ? v : undefined;
      },
      getBoolean: (key: string) => {
        const v = data.get(key);
        return typeof v === 'boolean' ? v : undefined;
      },
      remove: (key: string) => data.delete(key),
      clearAll: () => data.clear(),
    };
  },
}));
