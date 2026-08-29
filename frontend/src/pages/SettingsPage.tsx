import { Heading, SimpleGrid, Text } from '@chakra-ui/react';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';

// TODO(Dashboard module): render AccountSettings + PlanSettings.
export function SettingsPage(): JSX.Element {
  return (
    <PageWrapper>
      <Heading size="lg" mb={6}>
        Settings
      </Heading>
      <SimpleGrid columns={{ base: 1, md: 2 }} spacing={4}>
        <GlassCard>
          <Text color="gray.400">Account settings coming soon.</Text>
        </GlassCard>
        <GlassCard>
          <Text color="gray.400">Plan settings coming soon.</Text>
        </GlassCard>
      </SimpleGrid>
    </PageWrapper>
  );
}
