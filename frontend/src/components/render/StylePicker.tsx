import {
  Box,
  SimpleGrid,
  Text,
  useColorModeValue,
  useRadio,
  useRadioGroup,
  type UseRadioProps,
} from '@chakra-ui/react';

export interface StylePreset {
  /** Key sent to the backend as `style_preset`. */
  key: string;
  label: string;
  description: string;
}

const STYLE_PRESETS: StylePreset[] = [
  {
    key: 'bold_captions',
    label: 'Bold Captions',
    description: 'Large animated captions with high-contrast highlights.',
  },
  {
    key: 'minimal',
    label: 'Minimal',
    description: 'Clean, understated captions with subtle motion.',
  },
  {
    key: 'neon',
    label: 'Neon',
    description: 'Vibrant neon-glow captions with punchy accents.',
  },
];

interface StyleOptionProps extends UseRadioProps {
  preset: StylePreset;
}

function StyleOption({ preset, ...radioProps }: StyleOptionProps): JSX.Element {
  const { getInputProps, getRadioProps } = useRadio(radioProps);
  const input = getInputProps();
  const checkbox = getRadioProps();

  const activeBg = useColorModeValue('brand.50', 'whiteAlpha.100');
  const activeBorder = useColorModeValue('brand.500', 'accent.300');
  const borderColor = useColorModeValue('gray.200', 'whiteAlpha.300');

  return (
    <Box as="label" cursor="pointer">
      <input {...input} />
      <Box
        {...checkbox}
        borderWidth="2px"
        borderRadius="xl"
        borderColor={radioProps.isChecked ? activeBorder : borderColor}
        bg={radioProps.isChecked ? activeBg : 'transparent'}
        px={4}
        py={3}
        transition="all 0.15s ease-out"
        _hover={{ transform: 'translateY(-2px) scale(1.02)' }}
        _active={{ transform: 'scale(0.98)' }}
      >
        <Text fontWeight="bold">{preset.label}</Text>
        <Text fontSize="sm" color="gray.500">
          {preset.description}
        </Text>
      </Box>
    </Box>
  );
}

export interface StylePickerProps {
  value: string | null;
  onChange: (stylePreset: string) => void;
  presets?: StylePreset[];
}

/**
 * Grid of selectable render style presets. Emits the backend-facing preset
 * key (e.g. "bold_captions") via onChange.
 */
export function StylePicker({
  value,
  onChange,
  presets = STYLE_PRESETS,
}: StylePickerProps): JSX.Element {
  const { getRootProps, getRadioProps } = useRadioGroup({
    name: 'style-preset',
    value: value ?? undefined,
    onChange,
  });

  return (
    <SimpleGrid {...getRootProps()} columns={{ base: 1, sm: 3 }} spacing={4}>
      {presets.map((preset) => (
        <StyleOption
          key={preset.key}
          preset={preset}
          {...getRadioProps({ value: preset.key })}
        />
      ))}
    </SimpleGrid>
  );
}

export default StylePicker;
