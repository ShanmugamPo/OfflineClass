import { useCallback, useEffect, useRef, useState } from 'react';
import { Flex, Heading, Spinner, Text, useToast } from '@chakra-ui/react';
import { useParams } from 'react-router-dom';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { GradientButton } from '../components/ui/GradientButton';
import { AnimatedList } from '../components/ui/AnimatedList';
import { ClipCard } from '../components/clips/ClipCard';
import clipService, { type UpdateClipPayload } from '../services/clipService';
import type { Clip } from '../types';

const POLL_INTERVAL_MS = 5000;
// Safety cap on how many empty-list polls to tolerate right after triggering
// generation, in case the Celery task fails before creating any Clip rows.
const MAX_EMPTY_POLLS = 12; // 12 * 5s = 1 minute

function hasActiveClips(clips: Clip[]): boolean {
  return clips.some((clip) => clip.status === 'pending' || clip.status === 'rendering');
}

export function ClipsGridPage(): JSX.Element {
  const { id } = useParams<{ id: string }>();
  const videoId = id ? Number(id) : NaN;
  const toast = useToast();

  const [clips, setClips] = useState<Clip[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const emptyPollCountRef = useRef(0);

  const stopPolling = useCallback((): void => {
    if (pollRef.current !== null) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  const refreshClips = useCallback(async (): Promise<Clip[]> => {
    const data = await clipService.listClips(videoId);
    setClips(data);
    return data;
  }, [videoId]);

  const startPolling = useCallback(
    (tolerateEmpty: boolean): void => {
      stopPolling();
      emptyPollCountRef.current = 0;
      pollRef.current = setInterval(() => {
        refreshClips()
          .then((data) => {
            if (data.length === 0 && tolerateEmpty) {
              emptyPollCountRef.current += 1;
              if (emptyPollCountRef.current >= MAX_EMPTY_POLLS) {
                stopPolling();
              }
              return;
            }
            if (!hasActiveClips(data)) {
              stopPolling();
            }
          })
          .catch(() => {
            stopPolling();
          });
      }, POLL_INTERVAL_MS);
    },
    [refreshClips, stopPolling]
  );

  useEffect(() => {
    if (Number.isNaN(videoId)) {
      setIsLoading(false);
      return;
    }

    let isMounted = true;
    setIsLoading(true);
    clipService
      .listClips(videoId)
      .then((data) => {
        if (!isMounted) return;
        setClips(data);
        if (hasActiveClips(data)) {
          startPolling(false);
        }
      })
      .catch(() => {
        if (isMounted) {
          toast({ title: 'Failed to load clips', status: 'error', duration: 4000 });
        }
      })
      .finally(() => {
        if (isMounted) setIsLoading(false);
      });

    return () => {
      isMounted = false;
      stopPolling();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [videoId]);

  const handleGenerate = async (): Promise<void> => {
    setIsGenerating(true);
    try {
      await clipService.generateClips(videoId);
      startPolling(true);
    } catch {
      toast({ title: 'Failed to start clip generation', status: 'error', duration: 4000 });
    } finally {
      setIsGenerating(false);
    }
  };

  const handleSaveClip = async (clipId: number, payload: UpdateClipPayload): Promise<void> => {
    const updated = await clipService.updateClip(clipId, payload);
    setClips((prev) => prev.map((clip) => (clip.id === clipId ? updated : clip)));
  };

  const handleDeleteClip = async (clipId: number): Promise<void> => {
    await clipService.deleteClip(clipId);
    setClips((prev) => prev.filter((clip) => clip.id !== clipId));
  };

  return (
    <PageWrapper>
      <Flex justify="space-between" align="center" mb={6} wrap="wrap" gap={3}>
        <Heading size="lg">Clips for video #{id}</Heading>
        <GradientButton
          type="button"
          onClick={handleGenerate}
          isLoading={isGenerating}
          isDisabled={Number.isNaN(videoId)}
        >
          Generate Clips
        </GradientButton>
      </Flex>

      {isLoading ? (
        <Flex justify="center" py={12}>
          <Spinner size="lg" thickness="3px" color="brand.500" />
        </Flex>
      ) : clips.length === 0 ? (
        <GlassCard>
          <Text color="gray.400">No clips generated yet.</Text>
        </GlassCard>
      ) : (
        <AnimatedList
          items={clips.map((clip) => (
            <ClipCard clip={clip} onSave={handleSaveClip} onDelete={handleDeleteClip} />
          ))}
          getKey={(index) => clips[index]?.id ?? index}
          display="grid"
          gridTemplateColumns={{ base: '1fr', md: 'repeat(2, 1fr)', lg: 'repeat(3, 1fr)' }}
          gap={4}
        />
      )}
    </PageWrapper>
  );
}

export default ClipsGridPage;
