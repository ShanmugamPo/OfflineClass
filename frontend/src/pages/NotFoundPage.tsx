import { Heading, Text } from '@chakra-ui/react';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';

export function NotFoundPage(): JSX.Element {
  return (
    <PageWrapper maxW="md">
      <GlassCard>
        <Heading size="md" mb={2}>
          Page not found
        </Heading>
        <Text color="gray.400">The page you are looking for does not exist.</Text>
      </GlassCard>
    </PageWrapper>
  );
}
