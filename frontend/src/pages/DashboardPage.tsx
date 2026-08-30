import { useEffect, useState } from 'react';
import {
  Flex,
  Heading,
  Link as ChakraLink,
  SimpleGrid,
  Skeleton,
  Stack,
  Text,
} from '@chakra-ui/react';
import { Link as RouterLink } from 'react-router-dom';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { GradientButton } from '../components/ui/GradientButton';
import { VideoJobTable } from '../components/videos/VideoJobTable';
import { UsageSummary } from '../components/billing/UsageSummary';
import { videoService } from '../services/videoService';
import type { VideoJob } from '../types';

const RECENT_JOBS_LIMIT = 5;

function RecentJobsCard(): JSX.Element {
  const [jobs, setJobs] = useState<VideoJob[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);

  useEffect(() => {
    let isMounted = true;

    videoService
      .listVideos()
      .then((data) => {
        if (isMounted) {
          setJobs(data.slice(0, RECENT_JOBS_LIMIT));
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

  return (
    <GlassCard>
      <Flex justify="space-between" align="center" mb={4}>
        <Heading size="md">Recent videos</Heading>
        <ChakraLink as={RouterLink} to="/videos" color="brand.500" fontWeight="medium">
          View all
        </ChakraLink>
      </Flex>

      {isLoading ? (
        <Stack spacing={3}>
          <Skeleton height="20px" />
          <Skeleton height="20px" />
          <Skeleton height="20px" />
        </Stack>
      ) : hasError ? (
        <Text color="gray.400">Unable to load your recent videos.</Text>
      ) : jobs.length === 0 ? (
        <Stack spacing={4} align="flex-start">
          <Text color="gray.400">You haven&apos;t submitted any videos yet.</Text>
          <GradientButton as={RouterLink} to="/videos/new">
            Submit your first video
          </GradientButton>
        </Stack>
      ) : (
        <VideoJobTable jobs={jobs} />
      )}
    </GlassCard>
  );
}

export function DashboardPage(): JSX.Element {
  return (
    <PageWrapper>
      <Heading size="lg" mb={6}>
        Dashboard
      </Heading>
      <SimpleGrid columns={{ base: 1, lg: 2 }} spacing={4} alignItems="start">
        <RecentJobsCard />
        <UsageSummary />
      </SimpleGrid>
    </PageWrapper>
  );
}

export default DashboardPage;
