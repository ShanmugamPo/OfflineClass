import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { ChakraProvider } from '@chakra-ui/react';
import { ScoreBadge } from './ScoreBadge';

describe('ScoreBadge', () => {
  it('renders "Unscored" when score is null', () => {
    render(
      <ChakraProvider>
        <ScoreBadge score={null} />
      </ChakraProvider>
    );
    expect(screen.getByText('Unscored')).toBeInTheDocument();
  });

  it('renders a rounded percentage for a mid-range score', () => {
    render(
      <ChakraProvider>
        <ScoreBadge score={0.8} />
      </ChakraProvider>
    );
    expect(screen.getByText('80%')).toBeInTheDocument();
  });

  it('clamps and rounds an out-of-range score to 100%', () => {
    render(
      <ChakraProvider>
        <ScoreBadge score={1.5} />
      </ChakraProvider>
    );
    expect(screen.getByText('100%')).toBeInTheDocument();
  });

  it('clamps a negative score to 0%', () => {
    render(
      <ChakraProvider>
        <ScoreBadge score={-0.2} />
      </ChakraProvider>
    );
    expect(screen.getByText('0%')).toBeInTheDocument();
  });
});
