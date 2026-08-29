// Minimal pub/sub so the axios interceptor in api.ts (which cannot import
// AuthContext directly without creating a circular dependency) can notify
// AuthProvider when it force-logs-out a user after a failed token refresh.

type LogoutListener = () => void;

const listeners = new Set<LogoutListener>();

export function onForcedLogout(listener: LogoutListener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function emitForcedLogout(): void {
  listeners.forEach((listener) => listener());
}
