import {
  Table,
  Thead,
  Tbody,
  Tr,
  Th,
  Td,
  TableContainer,
  Link as ChakraLink,
  Text,
} from '@chakra-ui/react';
import { Link as RouterLink } from 'react-router-dom';
import { motion } from 'framer-motion';
import type { VideoJob } from '../../types';
import { StatusBadge } from './StatusBadge';

const MotionTr = motion(Tr);

export interface VideoJobTableProps {
  jobs: VideoJob[];
}

function formatDuration(seconds: number | null): string {
  if (seconds === null) {
    return '—';
  }
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = Math.floor(seconds % 60);
  return `${minutes}:${remainingSeconds.toString().padStart(2, '0')}`;
}

function formatCreatedAt(isoDate: string): string {
  return new Date(isoDate).toLocaleString();
}

/**
 * Tabular listing of VideoJobs: title, duration, status, created date,
 * each row linking through to its detail page.
 */
export function VideoJobTable({ jobs }: VideoJobTableProps): JSX.Element {
  return (
    <TableContainer>
      <Table variant="simple">
        <Thead>
          <Tr>
            <Th>Title</Th>
            <Th>Duration</Th>
            <Th>Status</Th>
            <Th>Created</Th>
          </Tr>
        </Thead>
        <Tbody>
          {jobs.map((job) => (
            <MotionTr
              key={job.id}
              whileHover={{ scale: 1.01 }}
              transition={{ duration: 0.15, ease: 'easeOut' }}
            >
              <Td>
                <ChakraLink
                  as={RouterLink}
                  to={`/videos/${job.id}`}
                  fontWeight="medium"
                  color="brand.500"
                >
                  {job.title ?? job.youtubeUrl}
                </ChakraLink>
              </Td>
              <Td>
                <Text>{formatDuration(job.durationSeconds)}</Text>
              </Td>
              <Td>
                <StatusBadge status={job.status} />
              </Td>
              <Td>
                <Text color="gray.500">{formatCreatedAt(job.createdAt)}</Text>
              </Td>
            </MotionTr>
          ))}
        </Tbody>
      </Table>
    </TableContainer>
  );
}

export default VideoJobTable;
