import api from './api';
import type { RenderJob, RenderJobStatus } from '../types';

interface RawRenderJob {
  id: number;
  clip_id: number;
  style_preset: string;
  status: RenderJobStatus;
  output_file_path: string | null;
  created_at: string;
  updated_at: string;
}

function mapRenderJob(raw: RawRenderJob): RenderJob {
  return {
    id: raw.id,
    clipId: raw.clip_id,
    stylePreset: raw.style_preset,
    status: raw.status,
    outputFilePath: raw.output_file_path,
    createdAt: raw.created_at,
    updatedAt: raw.updated_at,
  };
}

/**
 * Starts a render job for a clip with the given style preset key.
 */
async function startRender(clipId: number, stylePreset: string): Promise<RenderJob> {
  const { data } = await api.post<RawRenderJob>(`/clips/${clipId}/render`, {
    style_preset: stylePreset,
  });
  return mapRenderJob(data);
}

/**
 * Fetches the current status of a render job. Intended to be polled while
 * the job is queued/rendering.
 */
async function getRenderStatus(id: number): Promise<RenderJob> {
  const { data } = await api.get<RawRenderJob>(`/renders/${id}`);
  return mapRenderJob(data);
}

/**
 * Returns the absolute URL for downloading the rendered file for a render
 * job. Intended for use as a link/href rather than an axios request.
 */
function getDownloadUrl(id: number): string {
  const baseURL = api.defaults.baseURL ?? '';
  return `${baseURL}/renders/${id}/download`;
}

export const renderService = {
  startRender,
  getRenderStatus,
  getDownloadUrl,
};

export default renderService;
