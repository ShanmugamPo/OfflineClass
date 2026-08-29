import api, { tokenStorage } from './api';
import type { AuthTokens, User } from '../types';

interface RawAuthTokens {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

interface RawUser {
  id: number;
  email: string;
  full_name: string | null;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
}

function mapUser(raw: RawUser): User {
  return {
    id: raw.id,
    email: raw.email,
    fullName: raw.full_name,
    isActive: raw.is_active,
    isVerified: raw.is_verified,
    createdAt: raw.created_at,
  };
}

function mapTokens(raw: RawAuthTokens): AuthTokens {
  return {
    accessToken: raw.access_token,
    refreshToken: raw.refresh_token,
    tokenType: raw.token_type,
  };
}

async function register(
  email: string,
  password: string,
  fullName?: string
): Promise<User> {
  const { data } = await api.post<RawUser>('/auth/register', {
    email,
    password,
    full_name: fullName ?? null,
  });
  return mapUser(data);
}

async function login(email: string, password: string): Promise<AuthTokens> {
  const { data } = await api.post<RawAuthTokens>('/auth/login', {
    email,
    password,
  });
  const tokens = mapTokens(data);
  tokenStorage.setTokens(tokens.accessToken, tokens.refreshToken);
  return tokens;
}

async function refresh(): Promise<AuthTokens> {
  const refreshToken = tokenStorage.getRefreshToken();
  if (!refreshToken) {
    throw new Error('No refresh token available');
  }
  const { data } = await api.post<RawAuthTokens>('/auth/refresh', {
    refresh_token: refreshToken,
  });
  const tokens = mapTokens(data);
  tokenStorage.setTokens(tokens.accessToken, tokens.refreshToken);
  return tokens;
}

async function logout(): Promise<void> {
  const refreshToken = tokenStorage.getRefreshToken();
  try {
    if (refreshToken) {
      await api.post('/auth/logout', { refresh_token: refreshToken });
    }
  } finally {
    tokenStorage.clear();
  }
}

async function getMe(): Promise<User> {
  const { data } = await api.get<RawUser>('/auth/me');
  return mapUser(data);
}

async function updateMe(fullName: string): Promise<User> {
  const { data } = await api.put<RawUser>('/auth/me', { full_name: fullName });
  return mapUser(data);
}

export const authService = {
  register,
  login,
  refresh,
  logout,
  getMe,
  updateMe,
};

export default authService;
