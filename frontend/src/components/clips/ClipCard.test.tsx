import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ChakraProvider } from '@chakra-ui/react';
import { MemoryRouter } from 'react-router-dom';
import { ClipCard } from './ClipCard';
import type { Clip } from '../../types';

const baseClip: Clip = {
  id: 1,
  videoJobId: 10,
  startTime: 5,
  endTime: 25,
  title: 'A great highlight',
  score: 0.8,
  status: 'pending',
  renderedFilePath: null,
  createdAt: '2026-01-01T00:00:00Z',
  updatedAt: '2026-01-01T00:00:00Z',
};

function renderCard(clip: Clip, onSave = vi.fn(), onDelete = vi.fn()) {
  render(
    <ChakraProvider>
      <MemoryRouter>
        <ClipCard clip={clip} onSave={onSave} onDelete={onDelete} />
      </MemoryRouter>
    </ChakraProvider>
  );
  return { onSave, onDelete };
}

describe('ClipCard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders the clip title, status, and score', () => {
    renderCard(baseClip);

    expect(screen.getByText('A great highlight')).toBeInTheDocument();
    expect(screen.getByText('pending')).toBeInTheDocument();
    expect(screen.getByText('80%')).toBeInTheDocument();
  });

  it('falls back to a numbered title when clip.title is null', () => {
    renderCard({ ...baseClip, title: null });
    expect(screen.getByText('Clip #1')).toBeInTheDocument();
  });

  it('shows "Preview not ready" when the clip is not ready', () => {
    renderCard(baseClip);
    expect(screen.getByText('Preview not ready')).toBeInTheDocument();
  });

  it('shows "Render failed" when the clip failed', () => {
    renderCard({ ...baseClip, status: 'failed' });
    expect(screen.getByText('Render failed')).toBeInTheDocument();
  });

  it('disables Save until the trim range is changed', () => {
    renderCard(baseClip);
    expect(screen.getByRole('button', { name: /save/i })).toBeDisabled();
  });

  it('enables Save after editing the start time, and calls onSave with the new range', async () => {
    const user = userEvent.setup();
    const { onSave } = renderCard(baseClip);

    const startInput = screen.getByDisplayValue('5');
    await user.clear(startInput);
    await user.type(startInput, '8');

    const saveButton = screen.getByRole('button', { name: /save/i });
    expect(saveButton).toBeEnabled();

    await user.click(saveButton);

    expect(onSave).toHaveBeenCalledWith(1, expect.objectContaining({ startTime: 8, endTime: 25 }));
  });

  it('resets the trim inputs when Discard is clicked', async () => {
    const user = userEvent.setup();
    renderCard(baseClip);

    const startInput = screen.getByDisplayValue('5') as HTMLInputElement;
    await user.clear(startInput);
    await user.type(startInput, '8');
    expect(screen.getByDisplayValue('8')).toBeInTheDocument();

    await user.click(screen.getByText('Discard'));

    expect(screen.getByDisplayValue('5')).toBeInTheDocument();
  });

  it('calls onDelete when Delete is clicked', async () => {
    const user = userEvent.setup();
    const { onDelete } = renderCard(baseClip);

    await user.click(screen.getByText('Delete'));

    expect(onDelete).toHaveBeenCalledWith(1);
  });
});
