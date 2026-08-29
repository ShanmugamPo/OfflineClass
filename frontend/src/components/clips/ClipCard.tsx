import { useEffect, useState } from 'react';
import {
  AspectRatio,
  Badge,
  Box,
  Flex,
  HStack,
  Heading,
  NumberDecrementStepper,
  NumberIncrementStepper,
  NumberInput,
  NumberInputField,
  NumberInputStepper,
  Stack,
  Text,
  useToast,
} from '@chakra-ui/react';
import { Link as RouterLink } from 'react-router-dom';
import type { Clip, ClipStatus } from '../../types';
import type { UpdateClipPayload } from '../../services/clipService';
import { GlassCard } from '../ui/GlassCard';
import { GradientButton } from '../ui/GradientButton';
import { ScoreBadge } from './ScoreBadge';
import api from '../../services/api';

export interface ClipCardProps {
  clip: Clip;
  onSave: (id: number, payload: UpdateClipPayload) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
}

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

/**
 * Card for a single generated clip: preview, score, status, inline trim
 * controls (start/end seconds), and save/discard/render/delete actions.
 */
export function ClipCard({ clip, onSave, onDelete }: ClipCardProps): JSX.Element {
  const [startTime, setStartTime] = useState<number>(clip.startTime);
  const [endTime, setEndTime] = useState<number>(clip.endTime);
  const [isSaving, setIsSaving] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const toast = useToast();

  useEffect(() => {
    setStartTime(clip.startTime);
    setEndTime(clip.endTime);
  }, [clip.startTime, clip.endTime]);

  const isDirty = startTime !== clip.startTime || endTime !== clip.endTime;
  const isBusy = clip.status === 'rendering';

  const handleSave = async (): Promise<void> => {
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
      await onSave(clip.id, { startTime, endTime });
      toast({ title: 'Clip updated', status: 'success', duration: 2500 });
    } catch {
      toast({ title: 'Failed to update clip', status: 'error', duration: 4000 });
    } finally {
      setIsSaving(false);
    }
  };

  const handleDiscard = (): void => {
    setStartTime(clip.startTime);
    setEndTime(clip.endTime);
  };

  const handleDelete = async (): Promise<void> => {
    setIsDeleting(true);
    try {
      await onDelete(clip.id);
    } catch {
      toast({ title: 'Failed to delete clip', status: 'error', duration: 4000 });
      setIsDeleting(false);
    }
  };

  return (
    <GlassCard>
      <Stack spacing={4}>
        <AspectRatio ratio={9 / 16} maxH="260px" width="full">
          <Box borderRadius="lg" overflow="hidden" bg="blackAlpha.700">
            {clip.status === 'ready' && clip.renderedFilePath ? (
              <video
                src={resolveMediaUrl(clip.renderedFilePath)}
                controls
                preload="metadata"
                style={{ width: '100%', height: '100%', objectFit: 'cover' }}
              />
            ) : (
              <Flex align="center" justify="center" height="full">
                <Text color="whiteAlpha.700" fontSize="sm">
                  {clip.status === 'failed' ? 'Render failed' : 'Preview not ready'}
                </Text>
              </Flex>
            )}
          </Box>
        </AspectRatio>

        <Flex justify="space-between" align="center">
          <Heading size="sm" noOfLines={1}>
            {clip.title ?? `Clip #${clip.id}`}
          </Heading>
          <Badge colorScheme={STATUS_COLOR_SCHEME[clip.status]} borderRadius="full" px={2}>
            {clip.status}
          </Badge>
        </Flex>

        <ScoreBadge score={clip.score} />

        <HStack spacing={3}>
          <Box flex={1}>
            <Text fontSize="xs" color="gray.500" mb={1}>
              Start (s)
            </Text>
            <NumberInput
              size="sm"
              min={0}
              max={endTime}
              step={0.1}
              precision={1}
              value={startTime}
              isDisabled={isBusy || isSaving}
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
            <Text fontSize="xs" color="gray.500" mb={1}>
              End (s)
            </Text>
            <NumberInput
              size="sm"
              min={startTime}
              step={0.1}
              precision={1}
              value={endTime}
              isDisabled={isBusy || isSaving}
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

        <Flex justify="space-between" gap={2} wrap="wrap">
          <HStack spacing={2}>
            <GradientButton
              size="sm"
              onClick={handleSave}
              isLoading={isSaving}
              isDisabled={!isDirty || isBusy}
            >
              Save
            </GradientButton>
            <Box
              as="button"
              type="button"
              onClick={handleDiscard}
              disabled={!isDirty || isSaving}
              fontSize="sm"
              px={4}
              py={2}
              borderRadius="full"
              color="gray.500"
              _hover={{ color: 'gray.700' }}
            >
              Discard
            </Box>
          </HStack>
          <HStack spacing={2}>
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
              {isDeleting ? 'Deleting…' : 'Delete'}
            </Box>
            <GradientButton
              as={RouterLink}
              to={`/clips/${clip.id}/render`}
              size="sm"
            >
              Render
            </GradientButton>
          </HStack>
        </Flex>
      </Stack>
    </GlassCard>
  );
}

export default ClipCard;
