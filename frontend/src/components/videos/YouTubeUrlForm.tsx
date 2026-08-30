import { useState, type FormEvent } from 'react';
import { FormControl, FormErrorMessage, Input, Stack } from '@chakra-ui/react';
import { motion } from 'framer-motion';
import { GradientButton } from '../ui/GradientButton';
import { videoService } from '../../services/videoService';
import { extractApiErrorMessage } from '../../services/api';
import type { VideoJob } from '../../types';

const MotionInput = motion(Input);

const YOUTUBE_URL_PATTERN =
  /^(https?:\/\/)?(www\.|m\.)?(youtube\.com\/(watch\?v=|shorts\/)[\w-]{11}|youtu\.be\/[\w-]{11})/i;

export interface YouTubeUrlFormProps {
  /** Called with the created VideoJob once submission succeeds. */
  onSuccess: (job: VideoJob) => void;
}

function isValidYouTubeUrl(url: string): boolean {
  return YOUTUBE_URL_PATTERN.test(url.trim());
}

/**
 * Form for submitting a YouTube URL to be ingested. Validates the URL
 * format client-side before calling POST /api/v1/videos.
 */
export function YouTubeUrlForm({ onSuccess }: YouTubeUrlFormProps): JSX.Element {
  const [url, setUrl] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    setError(null);

    const trimmedUrl = url.trim();
    if (!trimmedUrl) {
      setError('Please enter a YouTube URL.');
      return;
    }
    if (!isValidYouTubeUrl(trimmedUrl)) {
      setError('That doesn\'t look like a valid YouTube URL.');
      return;
    }

    setIsSubmitting(true);
    try {
      const job = await videoService.submitVideo(trimmedUrl);
      onSuccess(job);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to submit video. Please try again.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} noValidate>
      <Stack spacing={4}>
        <FormControl isInvalid={error !== null}>
          <MotionInput
            whileFocus={{ scale: 1.01 }}
            transition={{ duration: 0.15, ease: 'easeOut' }}
            placeholder="https://www.youtube.com/watch?v=..."
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            isDisabled={isSubmitting}
            size="lg"
            borderRadius="xl"
          />
          {error !== null && <FormErrorMessage>{error}</FormErrorMessage>}
        </FormControl>
        <GradientButton type="submit" isLoading={isSubmitting} alignSelf="flex-start">
          Submit
        </GradientButton>
      </Stack>
    </form>
  );
}

export default YouTubeUrlForm;
