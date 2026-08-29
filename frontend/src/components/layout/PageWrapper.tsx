import type { ReactNode } from 'react';
import { Box, Container, type BoxProps } from '@chakra-ui/react';
import { motion } from 'framer-motion';

const MotionBox = motion(Box);

type ConflictingProps =
  | 'transition'
  | 'onAnimationStart'
  | 'onAnimationEnd'
  | 'onDrag'
  | 'onDragStart'
  | 'onDragEnd';

export interface PageWrapperProps extends Omit<BoxProps, ConflictingProps> {
  children: ReactNode;
}

/**
 * Wraps every route's page content: fades/slides in on mount, centers
 * content in a max-width container, and guarantees a full-height surface.
 */
export function PageWrapper({ children, maxW, ...rest }: PageWrapperProps): JSX.Element {
  return (
    <MotionBox
      initial={{ opacity: 0, x: -16 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: 16 }}
      transition={{ duration: 0.3, ease: 'easeOut' }}
      minH="100vh"
      {...rest}
    >
      <Container maxW={maxW ?? '6xl'} py={{ base: 6, md: 10 }}>
        {children}
      </Container>
    </MotionBox>
  );
}
