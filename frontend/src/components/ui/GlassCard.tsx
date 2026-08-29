import type { ReactNode } from 'react';
import { Box, useColorModeValue, type BoxProps } from '@chakra-ui/react';
import { motion } from 'framer-motion';

const MotionBox = motion(Box);

// framer-motion's `transition` and drag/animation event handlers collide
// with Chakra/React's own props of the same name — omit them here since
// GlassCard never needs to receive those from callers.
type ConflictingProps =
  | 'transition'
  | 'onAnimationStart'
  | 'onAnimationEnd'
  | 'onDrag'
  | 'onDragStart'
  | 'onDragEnd';

export interface GlassCardProps extends Omit<BoxProps, ConflictingProps> {
  children: ReactNode;
}

/**
 * Glassmorphism card: translucent, blurred background with a subtle border
 * and hover elevation. Used for clip cards, job summaries, dashboard tiles.
 */
export function GlassCard({ children, ...rest }: GlassCardProps): JSX.Element {
  const bg = useColorModeValue('rgba(255, 255, 255, 0.65)', 'rgba(27, 27, 43, 0.55)');
  const borderColor = useColorModeValue(
    'rgba(118, 39, 242, 0.15)',
    'rgba(168, 117, 255, 0.25)'
  );

  return (
    <MotionBox
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -6, scale: 1.015 }}
      transition={{ duration: 0.25, ease: 'easeOut' }}
      bg={bg}
      borderWidth="1px"
      borderColor={borderColor}
      borderRadius="2xl"
      boxShadow="0 8px 32px rgba(19, 5, 44, 0.18)"
      backdropFilter="blur(16px)"
      p={6}
      {...rest}
    >
      {children}
    </MotionBox>
  );
}
