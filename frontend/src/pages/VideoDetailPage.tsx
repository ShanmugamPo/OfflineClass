import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Heading,
  Stack,
  Text,
  Input,
  Tabs,
  TabList,
  TabPanels,
  Tab,
  TabPanel,
  HStack,
  Box,
} from '@chakra-ui/react';
import { Link as RouterLink, useParams } from 'react-router-dom';
import axios from 'axios';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { GradientButton } from '../components/ui/GradientButton';
import { AnimatedList } from '../components/ui/AnimatedList';
import { StatusBadge } from '../components/videos/StatusBadge';
import { videoService } from '../services/videoService';
import type { Transcript, VideoJob } from '../types';

const POLL_INTERVAL_MS = 5000;
// Transcription is a separate async task that only starts after the video
// finishes downloading, so the transcript may not exist yet the moment
// status flips to "downloaded" - poll for it instead of failing once.
const TRANSCRIPT_POLL_INTERVAL_MS = 4000;
const TRANSCRIPT_MAX_ATTEMPTS = 45; // 45 * 4s = 3 minutes

function isInProgress(job: VideoJob): boolean {
  return job.status !== 'downloaded' && job.status !== 'failed';
}

function formatTimestamp(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = Math.floor(seconds % 60);
  return `${minutes}:${remainingSeconds.toString().padStart(2, '0')}`;
}

export function VideoDetailPage(): JSX.Element {
  const { id } = useParams<{ id: string }>();
  const videoId = id !== undefined ? Number(id) : NaN;

  const [job, setJob] = useState<VideoJob | null>(null);
  const [jobError, setJobError] = useState<string | null>(null);

  const [transcript, setTranscript] = useState<Transcript | null>(null);
  const [transcriptError, setTranscriptError] = useState<string | null>(null);
  const [transcriptLoading, setTranscriptLoading] = useState(false);
  const [search, setSearch] = useState('');

  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const transcriptIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const fetchJob = useCallback(async (): Promise<void> => {
    if (Number.isNaN(videoId)) {
      return;
    }
    try {
      const data = await videoService.getVideo(videoId);
      setJob(data);
      setJobError(null);
    } catch {
      setJobError('Failed to load video.');
    }
  }, [videoId]);

  useEffect(() => {
    void fetchJob();
  }, [fetchJob]);

  useEffect(() => {
    const shouldPoll = job !== null && isInProgress(job);

    if (shouldPoll && intervalRef.current === null) {
      intervalRef.current = setInterval(() => {
        void fetchJob();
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
  }, [job, fetchJob]);

  useEffect(() => {
    if (job?.status !== 'downloaded' || Number.isNaN(videoId)) {
      return;
    }

    let isMounted = true;
    let attempts = 0;
    setTranscriptLoading(true);
    setTranscriptError(null);

    const stopPolling = (): void => {
      if (transcriptIntervalRef.current !== null) {
        clearInterval(transcriptIntervalRef.current);
        transcriptIntervalRef.current = null;
      }
    };

    const attemptFetch = (): void => {
      attempts += 1;
      videoService
        .getTranscript(videoId)
        .then((data) => {
          if (!isMounted) return;
          setTranscript(data);
          setTranscriptError(null);
          setTranscriptLoading(false);
          stopPolling();
        })
        .catch((err) => {
          if (!isMounted) return;
          const isNotReadyYet = axios.isAxiosError(err) && err.response?.status === 404;
          if (isNotReadyYet && attempts < TRANSCRIPT_MAX_ATTEMPTS) {
            // Transcription hasn't finished yet - keep polling.
            return;
          }
          setTranscriptError(
            isNotReadyYet
              ? 'Transcription is taking longer than expected. Try refreshing shortly.'
              : 'Failed to load transcript.'
          );
          setTranscriptLoading(false);
          stopPolling();
        });
    };

    attemptFetch();
    transcriptIntervalRef.current = setInterval(attemptFetch, TRANSCRIPT_POLL_INTERVAL_MS);

    return () => {
      isMounted = false;
      stopPolling();
    };
  }, [job?.status, videoId]);

  const filteredSegments =
    transcript?.segments.filter((segment) =>
      segment.text.toLowerCase().includes(search.toLowerCase())
    ) ?? [];

  return (
    <PageWrapper>
      <Stack spacing={6}>
        <Heading size="lg">{job?.title ?? `Video #${id ?? ''}`}</Heading>
        <GlassCard>
          {jobError !== null ? (
            <Text color="red.400">{jobError}</Text>
          ) : job === null ? (
            <Text color="gray.400">Loading video...</Text>
          ) : (
            <Stack spacing={3}>
              <HStack>
                <StatusBadge status={job.status} />
                {job.durationSeconds !== null && (
                  <Text color="gray.500">{formatTimestamp(job.durationSeconds)}</Text>
                )}
              </HStack>
              <Text color="gray.500" fontSize="sm">
                Submitted {new Date(job.createdAt).toLocaleString()}
              </Text>
              <Text fontSize="sm" wordBreak="break-all" color="gray.400">
                {job.youtubeUrl}
              </Text>
            </Stack>
          )}
        </GlassCard>

        <Tabs colorScheme="purple" isLazy>
          <TabList>
            <Tab>Transcript</Tab>
            <Tab>Clips</Tab>
          </TabList>
          <TabPanels>
            <TabPanel px={0}>
              <GlassCard>
                {job?.status !== 'downloaded' ? (
                  <Text color="gray.400">
                    Transcript will appear once the video finishes processing.
                  </Text>
                ) : transcriptLoading ? (
                  <Text color="gray.400">Transcript is being generated...</Text>
                ) : transcriptError !== null ? (
                  <Text color="red.400">{transcriptError}</Text>
                ) : (
                  <Stack spacing={4}>
                    <Input
                      placeholder="Search transcript..."
                      value={search}
                      onChange={(event) => setSearch(event.target.value)}
                      borderRadius="xl"
                    />
                    {filteredSegments.length === 0 ? (
                      <Text color="gray.400">No matching segments.</Text>
                    ) : (
                      <AnimatedList
                        items={filteredSegments.map((segment) => (
                          <Box key={`${segment.start}-${segment.end}`}>
                            <HStack align="start" spacing={3}>
                              <Text
                                color="brand.500"
                                fontWeight="semibold"
                                minW="12"
                                flexShrink={0}
                              >
                                {formatTimestamp(segment.start)}
                              </Text>
                              <Text>{segment.text}</Text>
                            </HStack>
                          </Box>
                        ))}
                      />
                    )}
                  </Stack>
                )}
              </GlassCard>
            </TabPanel>
            <TabPanel px={0}>
              <GlassCard>
                <Stack spacing={4}>
                  <Text color="gray.400">
                    Generate and manage clips from this video.
                  </Text>
                  <GradientButton
                    as={RouterLink}
                    to={`/videos/${id ?? ''}/clips`}
                    alignSelf="flex-start"
                  >
                    Go to clips
                  </GradientButton>
                </Stack>
              </GlassCard>
            </TabPanel>
          </TabPanels>
        </Tabs>
      </Stack>
    </PageWrapper>
  );
}

export default VideoDetailPage;
