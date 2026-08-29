import type { ReactNode } from 'react';
import { VStack, type StackProps } from '@chakra-ui/react';
import { motion, type Variants } from 'framer-motion';

const MotionVStack = motion(VStack);
const MotionItem = motion.div;

const containerVariants: Variants = {
  hidden: {},
  visible: {
    transition: { staggerChildren: 0.08 },
  },
};

const itemVariants: Variants = {
  hidden: { opacity: 0, y: 16 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.25, ease: 'easeOut' } },
};

type ConflictingProps =
  | 'transition'
  | 'onAnimationStart'
  | 'onAnimationEnd'
  | 'onDrag'
  | 'onDragStart'
  | 'onDragEnd';

export interface AnimatedListProps
  extends Omit<StackProps, ConflictingProps | 'children'> {
  items: ReactNode[];
  /** Optional stable key for each item; defaults to array index. */
  getKey?: (index: number) => string | number;
}

/**
 * Renders a vertical list with a staggered fade/slide-in animation.
 * Use for VideoJob tables, clip grids, transcript segments, notification feeds.
 */
export function AnimatedList({
  items,
  getKey,
  ...rest
}: AnimatedListProps): JSX.Element {
  return (
    <MotionVStack
      align="stretch"
      spacing={4}
      initial="hidden"
      animate="visible"
      variants={containerVariants}
      {...rest}
    >
      {items.map((item, index) => (
        <MotionItem key={getKey ? getKey(index) : index} variants={itemVariants}>
          {item}
        </MotionItem>
      ))}
    </MotionVStack>
  );
}
