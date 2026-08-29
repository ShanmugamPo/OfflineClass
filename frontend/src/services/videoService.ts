import api from './api';
import type { Transcript, TranscriptSegment, VideoJob, VideoJobStatus } from '../types';

interface RawVideoJob {
  id: number;
  youtube_url: string;
  title: string | null;
  duration_seconds: number | null;
  status: VideoJobStatus;
  created_at: string;
  updated_at: string;
}

interface RawTranscriptSegment {
  start: number;
  end: number;
  text: string;
}

interface RawTranscript {
  id: number;
  video_job_id: number;
  language: string;
  segments: RawTranscriptSegment[];
  full_text: string;
  created_at: string;
}

function mapVideoJob(raw: RawVideoJob): VideoJob {
  return {
    id: raw.id,
    youtubeUrl: raw.youtube_url,
    title: raw.title,
    durationSeconds: raw.duration_seconds,
    status: raw.status,
    createdAt: raw.created_at,
    updatedAt: raw.updated_at,
  };
}

function mapSegment(raw: RawTranscriptSegment): TranscriptSegment {
  return {
    start: raw.start,
    end: raw.end,
    text: raw.text,
  };
}

function mapTranscript(raw: RawTranscript): Transcript {
  return {
    id: raw.id,
    videoJobId: raw.video_job_id,
    language: raw.language,
    segments: raw.segments.map(mapSegment),
    fullText: raw.full_text,
    createdAt: raw.created_at,
  };
}

async function submitVideo(youtubeUrl: string): Promise<VideoJob> {
  const { data } = await api.post<RawVideoJob>('/videos', {
    youtube_url: youtubeUrl,
  });
  return mapVideoJob(data);
}

async function listVideos(): Promise<VideoJob[]> {
  const { data } = await api.get<RawVideoJob[]>('/videos');
  return data.map(mapVideoJob);
}

async function getVideo(id: number): Promise<VideoJob> {
  const { data } = await api.get<RawVideoJob>(`/videos/${id}`);
  return mapVideoJob(data);
}

async function deleteVideo(id: number): Promise<void> {
  await api.delete(`/videos/${id}`);
}

async function getTranscript(id: number): Promise<Transcript> {
  const { data } = await api.get<RawTranscript>(`/videos/${id}/transcript`);
  return mapTranscript(data);
}

/**
 * Returns the absolute URL for downloading the SRT file for a video job.
 * Intended for use as a link/download href rather than an axios request.
 */
function getTranscriptSrtUrl(id: number): string {
  const baseURL = api.defaults.baseURL ?? '';
  return `${baseURL}/videos/${id}/transcript/srt`;
}

export const videoService = {
  submitVideo,
  listVideos,
  getVideo,
  deleteVideo,
  getTranscript,
  getTranscriptSrtUrl,
};

export default videoService;
