import { useCallback, useEffect, useRef, useState } from 'react';
import { Flex, Heading, Text } from '@chakra-ui/react';
import { Link as RouterLink } from 'react-router-dom';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { GradientButton } from '../components/ui/GradientButton';
import { VideoJobTable } from '../components/videos/VideoJobTable';
import { videoService } from '../services/videoService';
import type { VideoJob } from '../types';

const POLL_INTERVAL_MS = 5000;

function isInProgress(job: VideoJob): boolean {
  return job.status !== 'downloaded' && job.status !== 'failed';
}

export function VideoListPage(): JSX.Element {
  const [jobs, setJobs] = useState<VideoJob[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const fetchJobs = useCallback(async (): Promise<void> => {
    try {
      const data = await videoService.listVideos();
      setJobs(data);
      setError(null);
    } catch {
      setError('Failed to load videos.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchJobs();
  }, [fetchJobs]);

  useEffect(() => {
    const shouldPoll = jobs.some(isInProgress);

    if (shouldPoll && intervalRef.current === null) {
      intervalRef.current = setInterval(() => {
        void fetchJobs();
      }, POLL_INTERVAL_MS);
    }

    if (!shouldPoll && intervalRef.current !== null) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }

    return () => {
      if (intervalRef.current !== null) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [jobs, fetchJobs]);

  return (
    <PageWrapper>
      <Flex justify="space-between" align="center" mb={6}>
        <Heading size="lg">Your videos</Heading>
        <GradientButton as={RouterLink} to="/videos/new">
          New video
        </GradientButton>
      </Flex>
      <GlassCard>
        {isLoading ? (
          <Text color="gray.400">Loading videos...</Text>
        ) : error !== null ? (
          <Text color="red.400">{error}</Text>
        ) : jobs.length === 0 ? (
          <Text color="gray.400">
            No videos yet. Submit a YouTube URL to get started.
          </Text>
        ) : (
          <VideoJobTable jobs={jobs} />
        )}
      </GlassCard>
    </PageWrapper>
  );
}

export default VideoListPage;
