import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { ChakraProvider } from '@chakra-ui/react';
import { StatusBadge } from './StatusBadge';
import type { VideoJobStatus } from '../../types';

function renderBadge(status: VideoJobStatus): void {
  render(
    <ChakraProvider>
      <StatusBadge status={status} />
    </ChakraProvider>
  );
}

describe('StatusBadge', () => {
  it('renders the "Queued" label for a queued job', () => {
    renderBadge('queued');
    expect(screen.getByText('Queued')).toBeInTheDocument();
  });

  it('renders the "Downloading" label for a downloading job', () => {
    renderBadge('downloading');
    expect(screen.getByText('Downloading')).toBeInTheDocument();
  });

  it('renders the "Downloaded" label for a downloaded job', () => {
    renderBadge('downloaded');
    expect(screen.getByText('Downloaded')).toBeInTheDocument();
  });

  it('renders the "Failed" label for a failed job', () => {
    renderBadge('failed');
    expect(screen.getByText('Failed')).toBeInTheDocument();
  });
});
