import { useCallback, useEffect, useState } from 'react';
import {
  AspectRatio,
  Badge,
  Box,
  Flex,
  Heading,
  HStack,
  NumberDecrementStepper,
  NumberIncrementStepper,
  NumberInput,
  NumberInputField,
  NumberInputStepper,
  Spinner,
  Stack,
  Text,
  useToast,
} from '@chakra-ui/react';
import { Link as RouterLink, useNavigate, useParams } from 'react-router-dom';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { GradientButton } from '../components/ui/GradientButton';
import { ScoreBadge } from '../components/clips/ScoreBadge';
import clipService from '../services/clipService';
import api from '../services/api';
import type { Clip, ClipStatus } from '../types';

const STATUS_COLOR_SCHEME: Record<ClipStatus, string> = {
  pending: 'gray',
  rendering: 'blue',
  ready: 'green',
  failed: 'red',
};

function resolveMediaUrl(path: string): string {
  const baseURL = api.defaults.baseURL ?? '';
  if (/^https?:\/\//i.test(path)) {
    return path;
  }
  return `${baseURL}/${path.replace(/^\//, '')}`;
}

export function ClipDetailPage(): JSX.Element {
  const { id } = useParams<{ id: string }>();
  const clipId = id ? Number(id) : NaN;
  const navigate = useNavigate();
  const toast = useToast();

  const [clip, setClip] = useState<Clip | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [startTime, setStartTime] = useState(0);
  const [endTime, setEndTime] = useState(0);
  const [isSaving, setIsSaving] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  const loadClip = useCallback(async (): Promise<void> => {
    if (Number.isNaN(clipId)) return;
    const data = await clipService.getClip(clipId);
    setClip(data);
    setStartTime(data.startTime);
    setEndTime(data.endTime);
  }, [clipId]);

  useEffect(() => {
    let isMounted = true;
    setIsLoading(true);
    loadClip()
      .catch(() => {
        if (isMounted) {
          toast({ title: 'Failed to load clip', status: 'error', duration: 4000 });
        }
      })
      .finally(() => {
        if (isMounted) setIsLoading(false);
      });
    return () => {
      isMounted = false;
    };
  }, [loadClip, toast]);

  const isDirty = clip !== null && (startTime !== clip.startTime || endTime !== clip.endTime);

  const handleSave = async (): Promise<void> => {
    if (!clip) return;
    if (endTime <= startTime) {
      toast({
        title: 'Invalid trim range',
        description: 'End time must be after start time.',
        status: 'warning',
        duration: 4000,
      });
      return;
    }
    setIsSaving(true);
    try {
      const updated = await clipService.updateClip(clip.id, { startTime, endTime });
      setClip(updated);
      toast({ title: 'Clip updated', status: 'success', duration: 2500 });
    } catch {
      toast({ title: 'Failed to update clip', status: 'error', duration: 4000 });
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async (): Promise<void> => {
    if (!clip) return;
    setIsDeleting(true);
    try {
      await clipService.deleteClip(clip.id);
      toast({ title: 'Clip deleted', status: 'success', duration: 2500 });
      navigate(`/videos/${clip.videoJobId}/clips`);
    } catch {
      toast({ title: 'Failed to delete clip', status: 'error', duration: 4000 });
      setIsDeleting(false);
    }
  };

  if (isLoading) {
    return (
      <PageWrapper>
        <Flex justify="center" py={12}>
          <Spinner size="lg" thickness="3px" color="brand.500" />
        </Flex>
      </PageWrapper>
    );
  }

  if (!clip) {
    return (
      <PageWrapper>
        <GlassCard>
          <Text color="gray.400">Clip not found.</Text>
        </GlassCard>
      </PageWrapper>
    );
  }

  return (
    <PageWrapper>
      <Stack spacing={6}>
        <Flex justify="space-between" align="center" wrap="wrap" gap={3}>
          <Heading size="lg">{clip.title ?? `Clip #${clip.id}`}</Heading>
          <Badge colorScheme={STATUS_COLOR_SCHEME[clip.status]} borderRadius="full" px={3} py={1}>
            {clip.status}
          </Badge>
        </Flex>

        <GlassCard>
          <Stack spacing={5}>
            <AspectRatio ratio={9 / 16} maxH="480px" width="full">
              <Box borderRadius="xl" overflow="hidden" bg="blackAlpha.700">
                {clip.status === 'ready' && clip.renderedFilePath ? (
                  <video
                    src={resolveMediaUrl(clip.renderedFilePath)}
                    controls
                    preload="metadata"
                    style={{ width: '100%', height: '100%', objectFit: 'contain' }}
                  />
                ) : (
                  <Flex align="center" justify="center" height="full">
                    <Text color="whiteAlpha.700">
                      {clip.status === 'failed' ? 'Render failed' : 'Preview not ready'}
                    </Text>
                  </Flex>
                )}
              </Box>
            </AspectRatio>

            <ScoreBadge score={clip.score} />

            <HStack spacing={4} align="start">
              <Box flex={1}>
                <Text fontSize="sm" color="gray.500" mb={1}>
                  Start (seconds)
                </Text>
                <NumberInput
                  min={0}
                  max={endTime}
                  step={0.1}
                  precision={1}
                  value={startTime}
                  isDisabled={clip.status === 'rendering' || isSaving}
                  onChange={(_, valueNumber) =>
                    setStartTime(Number.isNaN(valueNumber) ? 0 : valueNumber)
                  }
                >
                  <NumberInputField />
                  <NumberInputStepper>
                    <NumberIncrementStepper />
                    <NumberDecrementStepper />
                  </NumberInputStepper>
                </NumberInput>
              </Box>
              <Box flex={1}>
                <Text fontSize="sm" color="gray.500" mb={1}>
                  End (seconds)
                </Text>
                <NumberInput
                  min={startTime}
                  step={0.1}
                  precision={1}
                  value={endTime}
                  isDisabled={clip.status === 'rendering' || isSaving}
                  onChange={(_, valueNumber) =>
                    setEndTime(Number.isNaN(valueNumber) ? startTime : valueNumber)
                  }
                >
                  <NumberInputField />
                  <NumberInputStepper>
                    <NumberIncrementStepper />
                    <NumberDecrementStepper />
                  </NumberInputStepper>
                </NumberInput>
              </Box>
            </HStack>

            <Flex justify="space-between" wrap="wrap" gap={3}>
              <HStack spacing={3}>
                <GradientButton
                  onClick={handleSave}
                  isLoading={isSaving}
                  isDisabled={!isDirty || clip.status === 'rendering'}
                >
                  Save trim
                </GradientButton>
                <Box
                  as="button"
                  type="button"
                  onClick={handleDelete}
                  disabled={isDeleting}
                  fontSize="sm"
                  px={4}
                  py={2}
                  borderRadius="full"
                  color="red.400"
                  _hover={{ color: 'red.600' }}
                >
                  {isDeleting ? 'Deleting…' : 'Delete clip'}
                </Box>
              </HStack>
              <GradientButton as={RouterLink} to={`/clips/${clip.id}/render`}>
                Continue to render
              </GradientButton>
            </Flex>
          </Stack>
        </GlassCard>
      </Stack>
    </PageWrapper>
  );
}

export default ClipDetailPage;
