import axios, {
  AxiosError,
  type InternalAxiosRequestConfig,
} from 'axios';
import { emitForcedLogout } from './authEvents';

const ACCESS_TOKEN_KEY = 'tharunam_access_token';
const REFRESH_TOKEN_KEY = 'tharunam_refresh_token';

export const tokenStorage = {
  getAccessToken: (): string | null => localStorage.getItem(ACCESS_TOKEN_KEY),
  getRefreshToken: (): string | null =>
    localStorage.getItem(REFRESH_TOKEN_KEY),
  setTokens: (accessToken: string, refreshToken: string): void => {
    localStorage.setItem(ACCESS_TOKEN_KEY, accessToken);
    localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken);
  },
  clear: (): void => {
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
  },
};

interface RetryableRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

// Relative by default so requests go through nginx's own `/api` reverse
// proxy to the backend container in production (see frontend/nginx.conf) and
// through Vite's dev-server proxy locally (see vite.config.ts). Only set
// VITE_API_URL at build time if the frontend is served from a different
// origin than the backend/proxy.
const baseURL = `${import.meta.env.VITE_API_URL ?? ''}/api/v1`;

const api = axios.create({ baseURL });

api.interceptors.request.use((config) => {
  const token = tokenStorage.getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let isRefreshing = false;
let pendingRequests: Array<(token: string | null) => void> = [];

function subscribeToRefresh(callback: (token: string | null) => void): void {
  pendingRequests.push(callback);
}

function onRefreshed(token: string | null): void {
  pendingRequests.forEach((callback) => callback(token));
  pendingRequests = [];
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as RetryableRequestConfig | undefined;

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry
    ) {
      const refreshToken = tokenStorage.getRefreshToken();

      if (!refreshToken) {
        tokenStorage.clear();
        emitForcedLogout();
        window.location.href = '/login';
        return Promise.reject(error);
      }

      originalRequest._retry = true;

      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          subscribeToRefresh((newToken) => {
            if (!newToken) {
              reject(error);
              return;
            }
            originalRequest.headers.Authorization = `Bearer ${newToken}`;
            resolve(api(originalRequest));
          });
        });
      }

      isRefreshing = true;

      try {
        const { data } = await axios.post<{
          access_token: string;
          refresh_token: string;
        }>(`${baseURL}/auth/refresh`, { refresh_token: refreshToken });

        tokenStorage.setTokens(data.access_token, data.refresh_token);
        onRefreshed(data.access_token);
        originalRequest.headers.Authorization = `Bearer ${data.access_token}`;
        return api(originalRequest);
      } catch (refreshError) {
        onRefreshed(null);
        tokenStorage.clear();
        emitForcedLogout();
        window.location.href = '/login';
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

interface ApiErrorBody {
  error?: { code: string; message: string };
  detail?: string | Array<{ msg: string }>;
}

/**
 * Extracts a user-facing message from an API error response, matching the
 * backend's two error shapes: `{ error: { code, message } }` from
 * app.exceptions' AppException handler, and FastAPI's own
 * `{ detail: ... }` for request-validation failures. Falls back to
 * `fallback` when neither shape is present (network error, unexpected
 * response, etc).
 */
export function extractApiErrorMessage(error: unknown, fallback: string): string {
  if (!axios.isAxiosError(error)) {
    return fallback;
  }
  const body = error.response?.data as ApiErrorBody | undefined;
  if (body?.error?.message) {
    return body.error.message;
  }
  if (typeof body?.detail === 'string') {
    return body.detail;
  }
  if (Array.isArray(body?.detail) && body.detail.length > 0) {
    return body.detail.map((item) => item.msg).join(', ');
  }
  return fallback;
}

export default api;
