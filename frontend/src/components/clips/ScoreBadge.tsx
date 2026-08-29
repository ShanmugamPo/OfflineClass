import { Badge, HStack, Progress, Text } from '@chakra-ui/react';

export interface ScoreBadgeProps {
  /** Score in the 0-1 range, or null if not yet scored. */
  score: number | null;
}

function colorSchemeFor(percent: number): string {
  if (percent >= 75) return 'green';
  if (percent >= 50) return 'yellow';
  if (percent >= 25) return 'orange';
  return 'red';
}

/**
 * Visual indicator for a clip's virality/quality score. Renders a compact
 * progress bar with a colored percentage badge; falls back to a neutral
 * "Unscored" badge when the backend hasn't produced a score yet.
 */
export function ScoreBadge({ score }: ScoreBadgeProps): JSX.Element {
  if (score === null) {
    return (
      <Badge colorScheme="gray" borderRadius="full" px={3} py={1}>
        Unscored
      </Badge>
    );
  }

  const percent = Math.round(Math.max(0, Math.min(1, score)) * 100);
  const scheme = colorSchemeFor(percent);

  return (
    <HStack spacing={2} align="center" width="full">
      <Progress
        value={percent}
        colorScheme={scheme}
        size="sm"
        borderRadius="full"
        flex={1}
        aria-label="Clip score"
      />
      <Badge colorScheme={scheme} borderRadius="full" px={2}>
        <Text as="span" fontSize="xs" fontWeight="bold">
          {percent}%
        </Text>
      </Badge>
    </HStack>
  );
}

export default ScoreBadge;
