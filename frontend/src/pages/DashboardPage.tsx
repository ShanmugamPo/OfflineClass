import { Heading, SimpleGrid, Text } from '@chakra-ui/react';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';

// TODO(Dashboard module): render RecentJobsList + UsageSummary from
// GET /api/v1/videos and GET /api/v1/billing/subscription.
export function DashboardPage(): JSX.Element {
  return (
    <PageWrapper>
      <Heading size="lg" mb={6}>
        Dashboard
      </Heading>
      <SimpleGrid columns={{ base: 1, md: 2 }} spacing={4}>
        <GlassCard>
          <Text color="gray.400">Recent jobs coming soon.</Text>
        </GlassCard>
        <GlassCard>
          <Text color="gray.400">Usage summary coming soon.</Text>
        </GlassCard>
      </SimpleGrid>
    </PageWrapper>
  );
}
