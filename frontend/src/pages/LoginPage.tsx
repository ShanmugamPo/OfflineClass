import { Heading, Stack, Text, Link as ChakraLink } from '@chakra-ui/react';
import { Link as RouterLink } from 'react-router-dom';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { LoginForm } from '../components/auth/LoginForm';

export function LoginPage(): JSX.Element {
  return (
    <PageWrapper maxW="md">
      <Stack spacing={6}>
        <Heading size="lg">Log in to Tharunam</Heading>
        <GlassCard>
          <Stack spacing={4}>
            <LoginForm />
            <Text color="gray.400" fontSize="sm">
              Forgot your password?{' '}
              <ChakraLink as={RouterLink} to="/forgot-password" color="brand.400">
                Reset it
              </ChakraLink>
            </Text>
            <Text color="gray.400" fontSize="sm">
              Don&apos;t have an account?{' '}
              <ChakraLink as={RouterLink} to="/register" color="brand.400">
                Sign up
              </ChakraLink>
            </Text>
          </Stack>
        </GlassCard>
      </Stack>
    </PageWrapper>
  );
}
