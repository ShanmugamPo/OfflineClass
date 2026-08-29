import { useState, type FormEvent } from 'react';
import {
  Alert,
  AlertIcon,
  Center,
  FormControl,
  FormLabel,
  Heading,
  Input,
  Spinner,
  Stack,
  Text,
} from '@chakra-ui/react';
import { PageWrapper } from '../components/layout/PageWrapper';
import { GlassCard } from '../components/ui/GlassCard';
import { GradientButton } from '../components/ui/GradientButton';
import { useAuth } from '../context/AuthContext';

export function ProfilePage(): JSX.Element {
  const { user, isLoading, updateProfile, logout } = useAuth();
  const [fullName, setFullName] = useState(user?.fullName ?? '');
  const [isSaving, setIsSaving] = useState(false);
  const [status, setStatus] = useState<'idle' | 'success' | 'error'>('idle');

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setStatus('idle');
    setIsSaving(true);
    try {
      await updateProfile(fullName.trim());
      setStatus('success');
    } catch {
      setStatus('error');
    } finally {
      setIsSaving(false);
    }
  }

  if (isLoading) {
    return (
      <PageWrapper maxW="lg">
        <Center minH="40vh">
          <Spinner size="lg" color="brand.400" thickness="3px" />
        </Center>
      </PageWrapper>
    );
  }

  return (
    <PageWrapper maxW="lg">
      <Stack spacing={6}>
        <Heading size="lg">Your profile</Heading>
        <GlassCard>
          <Stack spacing={4}>
            {status === 'success' && (
              <Alert status="success" borderRadius="lg">
                <AlertIcon />
                Profile updated.
              </Alert>
            )}
            {status === 'error' && (
              <Alert status="error" borderRadius="lg">
                <AlertIcon />
                Could not update your profile. Please try again.
              </Alert>
            )}

            <form onSubmit={(event) => void handleSubmit(event)} noValidate>
              <Stack spacing={4}>
                <FormControl>
                  <FormLabel>Email</FormLabel>
                  <Input value={user?.email ?? ''} isReadOnly isDisabled />
                </FormControl>

                <FormControl>
                  <FormLabel>Full name</FormLabel>
                  <Input
                    type="text"
                    value={fullName}
                    onChange={(event) => setFullName(event.target.value)}
                    placeholder="Your name"
                  />
                </FormControl>

                <Text color="gray.400" fontSize="sm">
                  Member since{' '}
                  {user?.createdAt
                    ? new Date(user.createdAt).toLocaleDateString()
                    : '—'}
                </Text>

                <GradientButton type="submit" isLoading={isSaving}>
                  Save changes
                </GradientButton>
              </Stack>
            </form>

            <GradientButton
              type="button"
              variant="outline"
              bgGradient="none"
              bg="transparent"
              color="brand.400"
              onClick={() => void logout()}
            >
              Log out
            </GradientButton>
          </Stack>
        </GlassCard>
      </Stack>
    </PageWrapper>
  );
}
