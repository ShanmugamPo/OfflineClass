import { useState } from 'react';
import { Badge, Heading, Stack, Text, useToast } from '@chakra-ui/react';
import { GlassCard, type GlassCardProps } from '../ui/GlassCard';
import { GradientButton } from '../ui/GradientButton';
import { billingService } from '../../services/billingService';

export interface CreditPack {
  /** Identifier sent to the backend checkout endpoint. */
  id: string;
  name: string;
  /** Pre-formatted price display, e.g. "$19". */
  priceDisplay: string;
  /** Human-readable billing cadence, e.g. "one-time" or "/month". */
  billingCadence: string;
  /** Number of render minutes included in this pack. */
  minutesIncluded: number;
  /** Highlights this pack as the recommended option. */
  isFeatured?: boolean;
}

export interface CreditPackCardProps extends Omit<GlassCardProps, 'children'> {
  pack: CreditPack;
}

/**
 * Displays a single purchasable credit pack with its price and included
 * minutes, and starts a Dodo Payments checkout session when "Buy" is clicked.
 */
export function CreditPackCard({
  pack,
  ...rest
}: CreditPackCardProps): JSX.Element {
  const [isCheckingOut, setIsCheckingOut] = useState(false);
  const toast = useToast();

  const handleBuy = async (): Promise<void> => {
    setIsCheckingOut(true);
    try {
      await billingService.startCheckout(pack.id);
    } catch {
      toast({
        title: 'Could not start checkout',
        description: 'Please try again in a moment.',
        status: 'error',
        duration: 5000,
        isClosable: true,
      });
      setIsCheckingOut(false);
    }
  };

  return (
    <GlassCard
      borderColor={pack.isFeatured ? 'brand.400' : undefined}
      borderWidth={pack.isFeatured ? '2px' : undefined}
      {...rest}
    >
      <Stack spacing={4} align="stretch">
        <Stack spacing={1}>
          <Stack direction="row" justify="space-between" align="center">
            <Heading size="md">{pack.name}</Heading>
            {pack.isFeatured && (
              <Badge colorScheme="pink" borderRadius="full" px={2}>
                Popular
              </Badge>
            )}
          </Stack>
          <Text fontSize="sm" color="gray.400">
            {pack.minutesIncluded} minutes included
          </Text>
        </Stack>

        <Stack direction="row" align="baseline" spacing={1}>
          <Text fontSize="3xl" fontWeight="bold">
            {pack.priceDisplay}
          </Text>
          <Text fontSize="sm" color="gray.400">
            {pack.billingCadence}
          </Text>
        </Stack>

        <GradientButton
          type="button"
          width="full"
          isLoading={isCheckingOut}
          loadingText="Redirecting..."
          onClick={handleBuy}
        >
          Buy
        </GradientButton>
      </Stack>
    </GlassCard>
  );
}

export default CreditPackCard;
