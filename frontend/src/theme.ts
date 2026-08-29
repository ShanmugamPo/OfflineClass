import { extendTheme, type ThemeConfig } from '@chakra-ui/react';

const config: ThemeConfig = {
  initialColorMode: 'dark',
  useSystemColorMode: false,
};

// Brand palette: electric violet -> magenta, tuned for a video/media product
// (clip timelines, dark editor surfaces, energetic CTAs).
const colors = {
  brand: {
    50: '#f2e9ff',
    100: '#dac3ff',
    200: '#c19cff',
    300: '#a875ff',
    400: '#8f4dff',
    500: '#7627f2', // primary
    600: '#5c1ec0',
    700: '#43168e',
    800: '#2a0d5c',
    900: '#13052c',
  },
  accent: {
    50: '#ffe8f5',
    100: '#ffbfe0',
    200: '#ff95cb',
    300: '#ff6bb5',
    400: '#ff429f', // magenta accent for CTAs / highlight scoring
    500: '#e6207f',
    600: '#b41763',
    700: '#821048',
    800: '#50092d',
    900: '#210313',
  },
  surface: {
    50: '#f6f6fb',
    900: '#0b0b13', // editor / dashboard dark background
    800: '#13131f',
    700: '#1b1b2b',
  },
};

const fonts = {
  heading: `'Inter', -apple-system, BlinkMacSystemFont, sans-serif`,
  body: `'Inter', -apple-system, BlinkMacSystemFont, sans-serif`,
};

const styles = {
  global: (props: { colorMode: 'light' | 'dark' }) => ({
    body: {
      bg: props.colorMode === 'dark' ? 'surface.900' : 'gray.50',
      color: props.colorMode === 'dark' ? 'gray.100' : 'gray.800',
    },
  }),
};

const components = {
  Button: {
    baseStyle: {
      fontWeight: 'semibold',
      borderRadius: 'full',
    },
  },
  Card: {
    baseStyle: {
      container: {
        borderRadius: '2xl',
      },
    },
  },
};

export const theme = extendTheme({
  config,
  colors,
  fonts,
  styles,
  components,
});
