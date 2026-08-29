import type { ReactNode } from 'react';
import { Button, type ButtonProps } from '@chakra-ui/react';
import { motion } from 'framer-motion';

const MotionButton = motion(Button);

// framer-motion's `transition` and drag/animation event handlers collide
// with Chakra/React's own props of the same name.
type ConflictingProps =
  | 'transition'
  | 'onAnimationStart'
  | 'onAnimationEnd'
  | 'onDrag'
  | 'onDragStart'
  | 'onDragEnd';

export interface GradientButtonProps extends Omit<ButtonProps, ConflictingProps> {
  children: ReactNode;
  /**
   * Destination path when rendered polymorphically as a router link, e.g.
   * `<GradientButton as={Link} to="/videos/new">`.
   */
  to?: string;
}

/**
 * Primary call-to-action button with a brand gradient fill and
 * hover/tap micro-interactions. Use for every primary action
 * (submit URL, generate clips, render, checkout, etc.).
 */
export function GradientButton({
  children,
  ...rest
}: GradientButtonProps): JSX.Element {
  return (
    <MotionButton
      whileHover={{ scale: 1.03, y: -2 }}
      whileTap={{ scale: 0.97 }}
      transition={{ duration: 0.15, ease: 'easeOut' }}
      bgGradient="linear(to-r, brand.500, accent.400)"
      color="white"
      borderRadius="full"
      fontWeight="semibold"
      px={6}
      py={3}
      _hover={{
        bgGradient: 'linear(to-r, brand.400, accent.300)',
        boxShadow: '0 8px 24px rgba(230, 32, 127, 0.35)',
      }}
      _active={{
        bgGradient: 'linear(to-r, brand.600, accent.500)',
      }}
      {...rest}
    >
      {children}
    </MotionButton>
  );
}
