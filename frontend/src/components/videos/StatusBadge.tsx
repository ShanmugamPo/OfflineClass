import { Badge, type BadgeProps } from '@chakra-ui/react';
import type { VideoJobStatus } from '../../types';

export interface StatusBadgeProps extends Omit<BadgeProps, 'children' | 'colorScheme'> {
  status: VideoJobStatus;
}

const STATUS_COLOR_SCHEME: Record<VideoJobStatus, string> = {
  queued: 'gray',
  downloading: 'blue',
  downloaded: 'green',
  failed: 'red',
};

const STATUS_LABEL: Record<VideoJobStatus, string> = {
  queued: 'Queued',
  downloading: 'Downloading',
  downloaded: 'Downloaded',
  failed: 'Failed',
};

/**
 * Colored badge reflecting a VideoJob's current status.
 */
export function StatusBadge({ status, ...rest }: StatusBadgeProps): JSX.Element {
  return (
    <Badge
      colorScheme={STATUS_COLOR_SCHEME[status]}
      borderRadius="full"
      px={3}
      py={1}
      textTransform="capitalize"
      fontWeight="semibold"
      {...rest}
    >
      {STATUS_LABEL[status]}
    </Badge>
  );
}

export default StatusBadge;
