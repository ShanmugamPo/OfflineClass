// Core domain types for Tharunam, mirrored from the backend SQLAlchemy models
// described in PRPs/tharunam-prp.md. Keep these interfaces in sync with the
// backend schemas/*.py Pydantic response models.

export type VideoJobStatus =
  | 'queued'
  | 'downloading'
  | 'downloaded'
  | 'failed';

export type ClipStatus = 'pending' | 'rendering' | 'ready' | 'failed';

export type RenderJobStatus = 'queued' | 'rendering' | 'done' | 'failed';

export type SubscriptionStatus = 'active' | 'canceled' | 'past_due';

export interface User {
  id: number;
  email: string;
  fullName: string | null;
  isActive: boolean;
  isVerified: boolean;
  createdAt: string;
}

export interface TranscriptSegment {
  start: number;
  end: number;
  text: string;
}

export interface VideoJob {
  id: number;
  youtubeUrl: string;
  title: string | null;
  durationSeconds: number | null;
  status: VideoJobStatus;
  createdAt: string;
  updatedAt: string;
}

export interface Transcript {
  id: number;
  videoJobId: number;
  language: string;
  segments: TranscriptSegment[];
  fullText: string;
  createdAt: string;
}

export interface Clip {
  id: number;
  videoJobId: number;
  startTime: number;
  endTime: number;
  title: string | null;
  score: number | null;
  status: ClipStatus;
  renderedFilePath: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface RenderJob {
  id: number;
  clipId: number;
  stylePreset: string;
  status: RenderJobStatus;
  outputFilePath: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface Subscription {
  id: number;
  userId: number;
  plan: string;
  status: SubscriptionStatus;
  creditsRemaining: number;
  renewsAt: string | null;
}

// --- Auth request/response payloads ---

export interface LoginCredentials {
  email: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  fullName?: string;
}

export interface AuthTokens {
  accessToken: string;
  refreshToken: string;
  tokenType: string;
}

// --- Generic API envelope helpers ---

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

export interface ApiError {
  detail: string;
}
