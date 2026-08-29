import { useState } from 'react';
import { Heading, Stack, Text } from '@chakra-ui/react';
import { useParams } from 'react-router-dom';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { GradientButton } from '../components/ui/GradientButton';
import { StylePicker } from '../components/render/StylePicker';
import { RenderProgress } from '../components/render/RenderProgress';
import { renderService } from '../services/renderService';

export function RenderStylePage(): JSX.Element {
  const { id } = useParams<{ id: string }>();
  const clipId = Number(id);

  const [stylePreset, setStylePreset] = useState<string | null>(null);
  const [renderJobId, setRenderJobId] = useState<number | null>(null);
  const [isStarting, setIsStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleStartRender(): Promise<void> {
    if (!stylePreset || Number.isNaN(clipId)) return;

    setIsStarting(true);
    setError(null);
    try {
      const job = await renderService.startRender(clipId, stylePreset);
      setRenderJobId(job.id);
    } catch {
      setError('Unable to start render. Please try again.');
    } finally {
      setIsStarting(false);
    }
  }

  return (
    <PageWrapper>
      <Stack spacing={6}>
        <Heading size="lg">Render clip #{id}</Heading>
        <GlassCard>
          <Stack spacing={4}>
            <Text color="gray.400">Choose a caption style for this clip.</Text>
            <StylePicker value={stylePreset} onChange={setStylePreset} />
            {error && (
              <Text color="red.400" fontWeight="medium">
                {error}
              </Text>
            )}
            <GradientButton
              type="button"
              isDisabled={!stylePreset || isStarting || renderJobId !== null}
              isLoading={isStarting}
              onClick={handleStartRender}
            >
              Start render
            </GradientButton>
          </Stack>
        </GlassCard>
        {renderJobId !== null && (
          <GlassCard>
            <RenderProgress renderJobId={renderJobId} />
          </GlassCard>
        )}
      </Stack>
    </PageWrapper>
  );
}
