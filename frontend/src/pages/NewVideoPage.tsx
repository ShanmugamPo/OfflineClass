import { Heading, Stack } from '@chakra-ui/react';
import { useNavigate } from 'react-router-dom';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { YouTubeUrlForm } from '../components/videos/YouTubeUrlForm';
import type { VideoJob } from '../types';

export function NewVideoPage(): JSX.Element {
  const navigate = useNavigate();

  const handleSuccess = (job: VideoJob): void => {
    navigate(`/videos/${job.id}`);
  };

  return (
    <PageWrapper maxW="lg">
      <Stack spacing={6}>
        <Heading size="lg">Submit a YouTube video</Heading>
        <GlassCard>
          <YouTubeUrlForm onSuccess={handleSuccess} />
        </GlassCard>
      </Stack>
    </PageWrapper>
  );
}

export default NewVideoPage;
