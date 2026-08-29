import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { ChakraProvider } from '@chakra-ui/react';
import { GradientButton } from './GradientButton';

describe('GradientButton', () => {
  it('renders its children', () => {
    render(
      <ChakraProvider>
        <GradientButton>Generate clips</GradientButton>
      </ChakraProvider>
    );
    expect(screen.getByText('Generate clips')).toBeInTheDocument();
  });
});
