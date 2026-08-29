import { Heading, Stack, Text, Link as ChakraLink } from '@chakra-ui/react';
import { Link as RouterLink } from 'react-router-dom';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { RegisterForm } from '../components/auth/RegisterForm';

export function RegisterPage(): JSX.Element {
  return (
    <PageWrapper maxW="md">
      <Stack spacing={6}>
        <Heading size="lg">Create your account</Heading>
        <GlassCard>
          <Stack spacing={4}>
            <RegisterForm />
            <Text color="gray.400" fontSize="sm">
              Already have an account?{' '}
              <ChakraLink as={RouterLink} to="/login" color="brand.400">
                Log in
              </ChakraLink>
            </Text>
          </Stack>
        </GlassCard>
      </Stack>
    </PageWrapper>
  );
}
