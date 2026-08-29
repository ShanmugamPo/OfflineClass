import { useState, type FormEvent } from 'react';
import {
  Alert,
  AlertIcon,
  FormControl,
  FormLabel,
  Heading,
  Input,
  Link as ChakraLink,
  Stack,
  Text,
} from '@chakra-ui/react';
import { Link as RouterLink } from 'react-router-dom';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { GradientButton } from '../components/ui/GradientButton';

// TODO(Auth module): no backend endpoint exists yet for password reset
// requests. This page is UI-only — wire it up to a real
// POST /api/v1/auth/forgot-password (or similar) once the backend adds it.
export function ForgotPasswordPage(): JSX.Element {
  const [email, setEmail] = useState('');
  const [submitted, setSubmitted] = useState(false);

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    // No-op until a backend endpoint exists.
    setSubmitted(true);
  }

  return (
    <PageWrapper maxW="md">
      <Stack spacing={6}>
        <Heading size="lg">Reset your password</Heading>
        <GlassCard>
          <Stack spacing={4}>
            {submitted ? (
              <Alert status="success" borderRadius="lg">
                <AlertIcon />
                If an account exists for {email}, a reset link is on its way.
              </Alert>
            ) : (
              <form onSubmit={handleSubmit} noValidate>
                <Stack spacing={4}>
                  <Text color="gray.400">
                    Enter your email and we&apos;ll send you a link to reset your
                    password.
                  </Text>
                  <FormControl isRequired>
                    <FormLabel>Email</FormLabel>
                    <Input
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(event) => setEmail(event.target.value)}
                      placeholder="you@example.com"
                    />
                  </FormControl>
                  <GradientButton type="submit" width="full">
                    Send reset link
                  </GradientButton>
                </Stack>
              </form>
            )}
            <Text color="gray.400" fontSize="sm">
              Remembered your password?{' '}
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
