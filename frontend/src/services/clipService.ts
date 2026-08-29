import api from './api';
import type { Clip, ClipStatus } from '../types';

interface RawClip {
  id: number;
  video_job_id: number;
  start_time: number;
  end_time: number;
  title: string | null;
  score: number | null;
  status: ClipStatus;
  rendered_file_path: string | null;
  created_at: string;
  updated_at: string;
}

export interface UpdateClipPayload {
  startTime?: number;
  endTime?: number;
}

interface ClipGenerateResponse {
  video_job_id: number;
  status: string;
  message: string;
}

function mapClip(raw: RawClip): Clip {
  return {
    id: raw.id,
    videoJobId: raw.video_job_id,
    startTime: raw.start_time,
    endTime: raw.end_time,
    title: raw.title,
    score: raw.score,
    status: raw.status,
    renderedFilePath: raw.rendered_file_path,
    createdAt: raw.created_at,
    updatedAt: raw.updated_at,
  };
}

async function generateClips(videoId: number): Promise<void> {
  // Backend returns 202 + { video_job_id, status, message } and generates
  // clips asynchronously via a Celery task — poll listClips() to see them.
  await api.post<ClipGenerateResponse>(`/videos/${videoId}/clips/generate`);
}

async function listClips(videoId: number): Promise<Clip[]> {
  const { data } = await api.get<RawClip[]>(`/videos/${videoId}/clips`);
  return data.map(mapClip);
}

async function getClip(id: number): Promise<Clip> {
  const { data } = await api.get<RawClip>(`/clips/${id}`);
  return mapClip(data);
}

async function updateClip(
  id: number,
  payload: UpdateClipPayload
): Promise<Clip> {
  const body: Record<string, number> = {};
  if (payload.startTime !== undefined) {
    body.start_time = payload.startTime;
  }
  if (payload.endTime !== undefined) {
    body.end_time = payload.endTime;
  }
  const { data } = await api.put<RawClip>(`/clips/${id}`, body);
  return mapClip(data);
}

async function deleteClip(id: number): Promise<void> {
  await api.delete(`/clips/${id}`);
}

export const clipService = {
  generateClips,
  listClips,
  getClip,
  updateClip,
  deleteClip,
};

export default clipService;
