import { useEffect, useRef, useState } from 'react';
import { HStack, Progress, Stack, Text } from '@chakra-ui/react';
import { GradientButton } from '../ui/GradientButton';
import { renderService } from '../../services/renderService';
import type { RenderJob } from '../../types';

const POLL_INTERVAL_MS = 4000;

export interface RenderProgressProps {
  renderJobId: number;
  /** Called whenever a fresh render job status is fetched. */
  onStatusChange?: (job: RenderJob) => void;
}

const STATUS_LABEL: Record<RenderJob['status'], string> = {
  queued: 'Queued…',
  rendering: 'Rendering…',
  done: 'Render complete',
  failed: 'Render failed',
};

/**
 * Polls the render job status every few seconds while queued/rendering,
 * showing progress feedback, a download button once done, and an error
 * state if the job failed. Cleans up its polling timer on unmount.
 */
export function RenderProgress({
  renderJobId,
  onStatusChange,
}: RenderProgressProps): JSX.Element {
  const [job, setJob] = useState<RenderJob | null>(null);
  const [error, setError] = useState<string | null>(null);
  const onStatusChangeRef = useRef(onStatusChange);
  onStatusChangeRef.current = onStatusChange;

  useEffect(() => {
    let cancelled = false;
    let timeoutId: ReturnType<typeof setTimeout> | undefined;

    async function poll(): Promise<void> {
      try {
        const result = await renderService.getRenderStatus(renderJobId);
        if (cancelled) return;

        setJob(result);
        setError(null);
        onStatusChangeRef.current?.(result);

        if (result.status === 'queued' || result.status === 'rendering') {
          timeoutId = setTimeout(poll, POLL_INTERVAL_MS);
        }
      } catch {
        if (cancelled) return;
        setError('Unable to fetch render status.');
        timeoutId = setTimeout(poll, POLL_INTERVAL_MS);
      }
    }

    void poll();

    return () => {
      cancelled = true;
      if (timeoutId) {
        clearTimeout(timeoutId);
      }
    };
  }, [renderJobId]);

  if (error && !job) {
    return (
      <Text color="red.400" fontWeight="medium">
        {error}
      </Text>
    );
  }

  if (!job) {
    return <Progress size="sm" isIndeterminate borderRadius="full" />;
  }

  if (job.status === 'failed') {
    return (
      <Text color="red.400" fontWeight="medium">
        Render failed. Please try again.
      </Text>
    );
  }

  if (job.status === 'done') {
    return (
      <Stack spacing={3}>
        <Text color="green.400" fontWeight="medium">
          {STATUS_LABEL[job.status]}
        </Text>
        <GradientButton
          type="button"
          onClick={() => {
            window.open(
              renderService.getDownloadUrl(job.id),
              '_blank',
              'noopener,noreferrer'
            );
          }}
        >
          Download render
        </GradientButton>
      </Stack>
    );
  }

  return (
    <Stack spacing={2}>
      <HStack justify="space-between">
        <Text fontWeight="medium">{STATUS_LABEL[job.status]}</Text>
      </HStack>
      <Progress
        size="sm"
        isIndeterminate
        borderRadius="full"
        colorScheme="purple"
      />
    </Stack>
  );
}

export default RenderProgress;
