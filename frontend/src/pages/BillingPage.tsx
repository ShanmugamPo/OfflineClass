import { Heading, SimpleGrid, Stack } from '@chakra-ui/react';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { UsageSummary } from '../components/billing/UsageSummary';
import { CreditPackCard, type CreditPack } from '../components/billing/CreditPackCard';

// TODO(Payments module): these are placeholder packs for local development.
// Real pack ids, minute counts, and prices need to be configured against the
// live Dodo Payments product catalog before launch — coordinate with
// BACKEND-AGENT so `pack.id` matches what POST /api/v1/billing/checkout expects.
const CREDIT_PACKS: CreditPack[] = [
  {
    id: 'starter',
    name: 'Starter',
    priceDisplay: '$9',
    billingCadence: 'one-time',
    minutesIncluded: 60,
  },
  {
    id: 'pro',
    name: 'Pro',
    priceDisplay: '$29',
    billingCadence: 'one-time',
    minutesIncluded: 240,
    isFeatured: true,
  },
  {
    id: 'studio',
    name: 'Studio',
    priceDisplay: '$79',
    billingCadence: 'one-time',
    minutesIncluded: 800,
  },
];

export function BillingPage(): JSX.Element {
  return (
    <PageWrapper>
      <Stack spacing={6}>
        <Heading size="lg">Billing</Heading>

        <UsageSummary />

        <GlassCard>
          <Stack spacing={4}>
            <Heading size="md">Credit packs</Heading>
            <SimpleGrid columns={{ base: 1, md: 3 }} spacing={4}>
              {CREDIT_PACKS.map((pack) => (
                <CreditPackCard key={pack.id} pack={pack} />
              ))}
            </SimpleGrid>
          </Stack>
        </GlassCard>
      </Stack>
    </PageWrapper>
  );
}

export default BillingPage;
