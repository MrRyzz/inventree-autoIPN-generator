import type { InvenTreePluginContext } from '@inventreedb/ui';
import { Alert, Anchor, Box, Button, Group, Paper, Radio, Stack, Text, TextInput, Title } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { IconAlertCircle, IconAlertTriangle, IconEye, IconListCheck } from '@tabler/icons-react';
import { useCallback, useEffect, useState } from 'react';
import { PatternBuilder } from './builder';
import { usePreview } from './Settings';
import { BASE, BulkAssignModal, Chip, IntegrationWarning, MONO, RegexWarning, errorText } from './shared';

type CategoryRule = {
  id: number;
  name: string;
  prefix: string | null;
  pattern: string | null;
  effective_prefix: string | null;
  effective_pattern: string | null;
  prefix_inherited: boolean;
  default_pattern: string;
  example: string | null;
  note: string | null;
  subcategories_sharing_prefix: number;
  missing: number;
  flags: { interface: boolean; urls: boolean };
};

const SETTINGS_URL = '/settings/admin/plugin';
// Matches rules.NO_PREFIX_REASON on the server.
const NO_PREFIX = 'The category has no IPN prefix, and neither do its parents.';

function CategoryPanel({ context }: { context: InvenTreePluginContext }) {
  const [rule, setRule] = useState<CategoryRule | null>(null);
  const [failed, setFailed] = useState(false);
  const [prefix, setPrefix] = useState('');
  const [custom, setCustom] = useState(false);
  const [pattern, setPattern] = useState('');
  const [saving, setSaving] = useState(false);
  const [bulkOpen, setBulkOpen] = useState(false);

  const load = useCallback(() => {
    context.api
      .get(`${BASE}/category/${context.id}/`)
      .then((r) => {
        const data: CategoryRule = r.data;
        setRule(data);
        setPrefix(data.prefix ?? '');
        setCustom(!!data.pattern);
        setPattern(data.pattern ?? data.default_pattern);
      })
      .catch(() => setFailed(true));
  }, [context.api, context.id]);

  useEffect(load, [load]);

  const activePattern = custom ? pattern : (rule?.default_pattern ?? '');
  const shownPrefix = prefix || rule?.effective_prefix || 'PFX';
  const preview = usePreview(context, activePattern || '{seq:1}', [shownPrefix]);

  if (failed) return <IntegrationWarning urls={false} iface={true} />;
  if (!rule) return <Text c='dimmed'>Loading…</Text>;

  const dirty = prefix !== (rule.prefix ?? '') || custom !== !!rule.pattern || (custom && pattern !== rule.pattern);

  const save = () => {
    setSaving(true);
    context.api
      .post(`${BASE}/category/${rule.id}/`, { prefix, pattern: custom ? pattern : '' })
      .then(() => {
        notifications.show({ color: 'green', title: 'Saved', message: `IPN settings for ${rule.name} saved.` });
        load();
      })
      .catch((e) => notifications.show({ color: 'red', title: 'Not saved', message: errorText(e) }))
      .finally(() => setSaving(false));
  };

  const sharing = rule.subcategories_sharing_prefix;
  const prefixHint = rule.prefix
    ? sharing
      ? `Used by this category and ${sharing} subcategor${sharing === 1 ? 'y' : 'ies'} without their own prefix.`
      : 'Used by this category.'
    : rule.effective_prefix
      ? `Inherited from a parent category: ${rule.effective_prefix}. Type a prefix to override it.`
      : 'No prefix yet. Parts in this category get no IPN until one is set.';

  return (
    <Stack gap='lg' p='xs'>
      <Group justify='space-between'>
        <Title order={4}>IPN</Title>
        <Anchor size='sm' onClick={() => context.navigate(SETTINGS_URL)}>
          All categories in plugin settings
        </Anchor>
      </Group>

      <Stack gap={6}>
        <Text size='sm' fw={500}>
          Prefix
        </Text>
        <Group gap='md'>
          <TextInput
            w={140}
            value={prefix}
            placeholder={rule.effective_prefix ?? ''}
            onChange={(e) => setPrefix(e.currentTarget.value.toUpperCase())}
            styles={{ input: MONO }}
          />
          <Text size='sm' c='dimmed'>
            {prefixHint}
          </Text>
        </Group>
      </Stack>

      <Stack gap={10}>
        <Text size='sm' fw={500}>
          Pattern
        </Text>
        <Radio.Group value={custom ? 'custom' : 'default'} onChange={(v) => setCustom(v === 'custom')}>
          <Stack gap={10}>
            <Group gap={10}>
              <Radio value='default' label='Use default' />
              <Chip>{rule.default_pattern}</Chip>
            </Group>
            <Radio value='custom' label='Custom for this category' />
          </Stack>
        </Radio.Group>
        {custom && (
          <Box pl={28}>
            <PatternBuilder
              value={pattern}
              onChange={setPattern}
              error={preview && !preview.valid ? preview.error : undefined}
            />
          </Box>
        )}
      </Stack>

      {preview?.valid && preview.examples?.[0] && (
        <Group gap='md' p='sm' bg='var(--mantine-color-blue-light)' style={{ borderRadius: 6 }}>
          <IconEye size={16} color='var(--mantine-color-blue-6)' />
          <Text size='sm'>Next IPN looks like</Text>
          <Text size='sm' fw={600} style={MONO}>
            {preview.examples[0]}
          </Text>
        </Group>
      )}
      <RegexWarning problem={preview?.regex_problem} />

      {rule.missing > 0 && (
        <Paper withBorder p='sm' radius='md'>
          <Group justify='space-between'>
            <Group gap={8}>
              <IconAlertCircle size={16} color='var(--mantine-color-yellow-9)' />
              <Text size='sm'>
                {rule.missing} part{rule.missing === 1 ? '' : 's'} in this category {rule.missing === 1 ? 'has' : 'have'} no IPN.
              </Text>
            </Group>
            <Button variant='light' leftSection={<IconListCheck size={16} />} onClick={() => setBulkOpen(true)} disabled={dirty}>
              Assign IPNs
            </Button>
          </Group>
        </Paper>
      )}

      <Group justify='flex-end' gap='xs'>
        <Button variant='default' onClick={load} disabled={!dirty}>
          Reset
        </Button>
        <Button onClick={save} loading={saving} disabled={!dirty || (custom && preview?.valid === false)}>
          Save
        </Button>
      </Group>

      <BulkAssignModal
        context={context}
        opened={bulkOpen}
        onClose={() => setBulkOpen(false)}
        categoryId={rule.id}
        onDone={load}
      />
    </Stack>
  );
}

function PartPanel({ context }: { context: InvenTreePluginContext }) {
  const data = context.context ?? {};
  const name = data.category_name;
  const [busy, setBusy] = useState(false);

  const assign = () => {
    setBusy(true);
    context.api
      .post(`${BASE}/part/${data.part}/assign/`)
      .then((r) => {
        notifications.show({ color: 'green', title: 'IPN assigned', message: r.data.ipn });
        context.reloadInstance?.();
        context.reloadContent?.();
      })
      .catch((e) => notifications.show({ color: 'red', title: 'No IPN assigned', message: errorText(e) }))
      .finally(() => setBusy(false));
  };

  if (data.ready) {
    return (
      <Alert color='blue' icon={<IconAlertCircle size={18} />} title='No IPN yet'>
        <Stack gap={8} align='flex-start'>
          <Text size='sm'>
            This part was saved before its category had an IPN rule. Category "{name}" now uses the prefix{' '}
            <Text span style={MONO} fw={600}>
              {data.prefix ?? '-'}
            </Text>
            .
          </Text>
          <Button size='xs' leftSection={<IconListCheck size={14} />} onClick={assign} loading={busy}>
            Assign IPN
          </Button>
        </Stack>
      </Alert>
    );
  }

  return (
    <Alert color='yellow' icon={<IconAlertTriangle size={18} />} title='No IPN assigned'>
      <Stack gap={4}>
        <Text size='sm'>
          {data.reason && data.reason !== NO_PREFIX
            ? data.reason
            : name
              ? `Category "${name}" has no IPN prefix. Set a prefix and the IPN is filled when the part is saved again.`
              : 'This part has no category, so no IPN pattern applies. Pick a category with a prefix and save the part.'}
        </Text>
        {data.category && (
          <Anchor size='sm' fw={600} onClick={() => context.navigate(`/part/category/${data.category}/`)}>
            Set prefix for {name}
          </Anchor>
        )}
      </Stack>
    </Alert>
  );
}

export function renderCategoryPanel(context: InvenTreePluginContext) {
  return <CategoryPanel context={context} />;
}

export function renderPartPanel(context: InvenTreePluginContext) {
  return <PartPanel context={context} />;
}
