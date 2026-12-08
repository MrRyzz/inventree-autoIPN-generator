import type { InvenTreePluginContext } from '@inventreedb/ui';
import { Alert, Button, Code, Group, Modal, Stack, Table, Text } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { IconAlertCircle, IconInfoCircle } from '@tabler/icons-react';
import { useEffect, useState } from 'react';

export const BASE = '/plugin/autoipn';
export const MONO = { fontFamily: 'var(--mantine-font-family-monospace)' };
/** Table header style from the design: small, bold, uppercase, muted. */
export const HEAD = {
  fontSize: 'var(--mantine-font-size-xs)',
  fontWeight: 700,
  textTransform: 'uppercase' as const,
  color: 'var(--mantine-color-dimmed)',
};

export type CategoryRow = {
  id: number;
  name: string;
  pathstring: string;
  level: number;
  parent: number | null;
  prefix: string | null;
  pattern: string | null;
  effective_prefix: string | null;
  effective_pattern: string | null;
  prefix_inherited: boolean;
  example: string | null;
  note: string | null;
  missing: number;
};

export function errorText(error: any): string {
  const data = error?.response?.data;
  if (data && typeof data === 'object') {
    return Object.values(data).flat().join(' ');
  }
  return error?.message ?? 'Request failed';
}

/** Shown when the pattern makes IPNs that InvenTree's PART_IPN_REGEX setting would refuse. */
export function RegexWarning({ problem }: { problem?: string | null }) {
  if (!problem) return null;
  return (
    <Alert color='orange' icon={<IconAlertCircle size={16} />} title='Pattern does not match PART_IPN_REGEX'>
      {problem}
    </Alert>
  );
}

/** Shown when the plugin's API is unreachable because URL integration is off. */
export function IntegrationWarning({ urls, iface }: { urls: boolean; iface: boolean }) {
  if (urls && iface) return null;
  const missing = [!iface && '"Enable interface integration"', !urls && '"Enable URL integration"']
    .filter(Boolean)
    .join(' and ');
  return (
    <Alert color='yellow' icon={<IconAlertCircle size={16} />} title='Some plugin features are off'>
      Turn on {missing} in System Settings, Plugin Settings. IPNs are still assigned on save without them.
    </Alert>
  );
}

export function Chip({ children }: { children: React.ReactNode }) {
  return (
    <Code fz='xs' style={{ border: '1px solid var(--mantine-color-default-border)' }}>
      {children}
    </Code>
  );
}

type BulkRow = {
  category: number | null;
  path: string | null;
  prefix: string | null;
  parts: number;
  example: string | null;
  skipped: boolean;
  note: string | null;
};

/** "Assign missing IPNs" dialog: lists counts per category first, assigns on confirm. */
export function BulkAssignModal({
  context,
  opened,
  onClose,
  categoryId,
  onDone,
}: {
  context: InvenTreePluginContext;
  opened: boolean;
  onClose: () => void;
  categoryId?: number | null;
  onDone?: () => void;
}) {
  const [data, setData] = useState<{ total: number; assignable: number; rows: BulkRow[] } | null>(null);
  const [busy, setBusy] = useState(false);
  const query = categoryId ? `?category=${categoryId}` : '';

  useEffect(() => {
    if (!opened) return;
    setData(null);
    context.api
      .get(`${BASE}/bulk/preview/${query}`)
      .then((r) => setData(r.data))
      .catch((e) => notifications.show({ color: 'red', title: 'Could not load parts', message: errorText(e) }));
  }, [opened, query]);

  const skipped = data ? data.total - data.assignable : 0;

  const assign = () => {
    setBusy(true);
    context.api
      .post(`${BASE}/bulk/assign/${query}`)
      .then((r) => {
        const { assigned, failed } = r.data;
        notifications.show({
          color: failed.length ? 'yellow' : 'green',
          title: `${assigned} IPNs assigned`,
          message: failed.length
            ? `${failed.length} parts failed: ${failed[0].name}: ${failed[0].error}`
            : 'Parts that already had an IPN were not touched.',
        });
        onDone?.();
        onClose();
      })
      .catch((e) => notifications.show({ color: 'red', title: 'Assign failed', message: errorText(e) }))
      .finally(() => setBusy(false));
  };

  return (
    <Modal opened={opened} onClose={onClose} title={<Text fw={600} size='lg'>Assign missing IPNs</Text>} size='xl'>
      {!data ? (
        <Text c='dimmed'>Loading…</Text>
      ) : data.total === 0 ? (
        <Text>Every part already has an IPN.</Text>
      ) : (
        <Stack gap='md'>
          <Text size='sm'>
            {data.total} parts have no IPN. Check the list, then assign. Parts that already have an IPN are not
            touched.
          </Text>
          <Table withTableBorder verticalSpacing='xs'>
            <Table.Thead bg='var(--mantine-color-default-hover)'>
              <Table.Tr>
                <Table.Th style={HEAD}>Category</Table.Th>
                <Table.Th style={HEAD}>Prefix</Table.Th>
                <Table.Th style={HEAD}>Parts</Table.Th>
                <Table.Th style={HEAD}>Example</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {data.rows.map((row) => (
                <Table.Tr key={row.category ?? 'none'} bg={row.skipped ? 'var(--mantine-color-yellow-light)' : undefined}>
                  <Table.Td>{row.path?.replaceAll('/', ' / ') ?? 'No category'}</Table.Td>
                  <Table.Td style={row.prefix ? MONO : undefined} c={row.prefix ? undefined : 'yellow.9'}>
                    {row.prefix ?? 'none'}
                  </Table.Td>
                  <Table.Td>{row.parts}</Table.Td>
                  <Table.Td>
                    {row.skipped ? (
                      <Group gap={6} c='yellow.9' wrap='nowrap'>
                        <IconAlertCircle size={14} />
                        <Text size='sm' title={row.note ?? undefined}>
                          {row.prefix ? 'Skipped, see note' : 'Skipped, no prefix'}
                        </Text>
                      </Group>
                    ) : (
                      <Text size='sm' style={MONO} c='dimmed'>
                        {row.example}
                      </Text>
                    )}
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
          <Alert color='blue' icon={<IconInfoCircle size={16} />} p='sm'>
            {data.assignable} parts will get an IPN.
            {skipped > 0 && ` ${skipped} are skipped until their category has a prefix.`}
          </Alert>
          <Group justify='flex-end'>
            <Button variant='default' onClick={onClose}>
              Cancel
            </Button>
            <Button onClick={assign} loading={busy} disabled={data.assignable === 0}>
              Assign {data.assignable} IPNs
            </Button>
          </Group>
        </Stack>
      )}
    </Modal>
  );
}

