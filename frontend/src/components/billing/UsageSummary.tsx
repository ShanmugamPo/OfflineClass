import { useEffect, useState } from 'react';
import { Badge, HStack, Heading, Skeleton, Stack, Text } from '@chakra-ui/react';
import { GlassCard, type GlassCardProps } from '../ui/GlassCard';
import { billingService } from '../../services/billingService';
import type { Subscription, SubscriptionStatus } from '../../types';

type UsageSummaryProps = Omit<GlassCardProps, 'children'>;

function statusColorScheme(status: SubscriptionStatus): string {
  switch (status) {
    case 'active':
      return 'green';
    case 'past_due':
      return 'orange';
    case 'canceled':
      return 'gray';
    default:
      return 'gray';
  }
}

function formatRenewsAt(renewsAt: string | null): string {
  if (!renewsAt) {
    return 'No renewal scheduled';
  }
  const date = new Date(renewsAt);
  if (Number.isNaN(date.getTime())) {
    return 'No renewal scheduled';
  }
  return `Renews ${date.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  })}`;
}

/**
 * Summarizes the caller's current billing plan, remaining credits, and next
 * renewal date. Fetches the subscription on mount from
 * GET /api/v1/billing/subscription.
 */
export function UsageSummary({ ...rest }: UsageSummaryProps): JSX.Element {
  const [subscription, setSubscription] = useState<Omit<
    Subscription,
    'id' | 'userId'
  > | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);

  useEffect(() => {
    let isMounted = true;

    billingService
      .getSubscription()
      .then((data) => {
        if (isMounted) {
          setSubscription(data);
        }
      })
      .catch(() => {
        if (isMounted) {
          setHasError(true);
        }
      })
      .finally(() => {
        if (isMounted) {
          setIsLoading(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  if (isLoading) {
    return (
      <GlassCard {...rest}>
        <Stack spacing={3}>
          <Skeleton height="24px" width="40%" />
          <Skeleton height="16px" width="60%" />
          <Skeleton height="16px" width="30%" />
        </Stack>
      </GlassCard>
    );
  }

  if (hasError || !subscription) {
    return (
      <GlassCard {...rest}>
        <Text color="gray.400">Unable to load your subscription details.</Text>
      </GlassCard>
    );
  }

  return (
    <GlassCard {...rest}>
      <Stack spacing={3}>
        <HStack justify="space-between" align="center">
          <Heading size="md">{subscription.plan}</Heading>
          <Badge
            colorScheme={statusColorScheme(subscription.status)}
            borderRadius="full"
            px={3}
            py={1}
            textTransform="capitalize"
          >
            {subscription.status.replace('_', ' ')}
          </Badge>
        </HStack>
        <Text fontSize="2xl" fontWeight="bold">
          {subscription.creditsRemaining} credits remaining
        </Text>
        <Text fontSize="sm" color="gray.400">
          {formatRenewsAt(subscription.renewsAt)}
        </Text>
      </Stack>
    </GlassCard>
  );
}

export default UsageSummary;
