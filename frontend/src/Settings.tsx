import type { InvenTreePluginContext } from '@inventreedb/ui';
import {
  ActionIcon,
  Badge,
  Button,
  FileButton,
  Group,
  Paper,
  Select,
  Stack,
  Table,
  Text,
  TextInput,
} from '@mantine/core';
import { notifications } from '@mantine/notifications';
import {
  IconCornerDownRight,
  IconDownload,
  IconEye,
  IconFolder,
  IconListCheck,
  IconPencil,
  IconSearch,
  IconSparkles,
  IconUpload,
} from '@tabler/icons-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { BASE, BulkAssignModal, type CategoryRow, Chip, HEAD, IntegrationWarning, MONO, errorText } from './shared';

type Suggestion = { category_id: number; prefix: string; conflict: boolean };
type Overview = {
  settings: Record<string, string>;
  flags: { interface: boolean; urls: boolean };
  categories: CategoryRow[];
};

/** Validate a pattern on the server and show a few example IPNs. */
export function usePreview(context: InvenTreePluginContext, pattern: string, prefixes?: string[]) {
  const [result, setResult] = useState<{ valid: boolean; error?: string; examples?: string[] } | null>(null);
  const key = prefixes?.join(',');
  useEffect(() => {
    const timer = setTimeout(() => {
      context.api
        .post(`${BASE}/preview/`, { pattern, prefixes })
        .then((r) => setResult(r.data))
        .catch(() => setResult(null));
    }, 300);
    return () => clearTimeout(timer);
  }, [pattern, key]);
  return result;
}

function saveSetting(context: InvenTreePluginContext, key: string, value: string) {
  return context.api.patch(`/api/plugins/autoipn/settings/${key}/`, { value });
}

function PatternCard({ context, settings, onSaved }: { context: InvenTreePluginContext; settings: Record<string, string>; onSaved: () => void }) {
  const [pattern, setPattern] = useState(settings.DEFAULT_PATTERN);
  const [fallback, setFallback] = useState(settings.FALLBACK_PATTERN);
  const preview = usePreview(context, pattern);

  const save = (key: string, value: string) =>
    saveSetting(context, key, value)
      .then(onSaved)
      .catch((e) => notifications.show({ color: 'red', title: 'Not saved', message: errorText(e) }));

  return (
    <Paper withBorder p='lg' radius='md'>
      <Group align='flex-start' gap='xl'>
        <Stack gap={8} style={{ flex: '1 1 360px' }}>
          <TextInput
            label='Default pattern'
            value={pattern}
            onChange={(e) => setPattern(e.currentTarget.value)}
            onBlur={() => pattern !== settings.DEFAULT_PATTERN && preview?.valid && save('DEFAULT_PATTERN', pattern)}
            error={preview && !preview.valid ? preview.error : undefined}
            styles={{ input: MONO }}
          />
          <Group gap={6}>
            <Text size='xs' c='dimmed'>
              Variables:
            </Text>
            <Chip>{'{prefix}'}</Chip>
            <Chip>{'{seq:N}'}</Chip>
            <Chip>{'{rand:N}'}</Chip>
            <Text size='xs' c='dimmed'>
              Anything else is literal text.
            </Text>
          </Group>
          {preview?.valid && (
            <Group gap='md' p='sm' bg='var(--mantine-color-blue-light)' style={{ borderRadius: 6 }}>
              <IconEye size={16} color='var(--mantine-color-blue-6)' />
              <Text size='sm'>Preview</Text>
              {preview.examples?.map((example, i) => (
                <Text key={example} size='sm' fw={i === 0 ? 600 : 400} c={i === 0 ? undefined : 'dimmed'} style={MONO}>
                  {example}
                </Text>
              ))}
            </Group>
          )}
        </Stack>
        <Stack gap='md' style={{ flex: '1 1 280px', maxWidth: 420 }}>
          <Select
            label='Sequence scope'
            description='{seq:N} counts separately for each prefix, or once for all parts.'
            data={[
              { value: 'prefix', label: 'Per prefix' },
              { value: 'global', label: 'Global' },
            ]}
            value={settings.SEQ_SCOPE}
            onChange={(v) => v && save('SEQ_SCOPE', v)}
            allowDeselect={false}
            inputWrapperOrder={['label', 'input', 'description']}
          />
          <Select
            label='Category without a prefix'
            description='Or use a fallback pattern without {prefix}, e.g. PRT-{seq:5}.'
            data={[
              { value: 'skip', label: 'Leave IPN empty and warn' },
              { value: 'fallback', label: 'Use a fallback pattern' },
            ]}
            value={settings.NO_PREFIX_MODE}
            onChange={(v) => v && save('NO_PREFIX_MODE', v)}
            allowDeselect={false}
            inputWrapperOrder={['label', 'input', 'description']}
          />
          {settings.NO_PREFIX_MODE === 'fallback' && (
            <TextInput
              label='Fallback pattern'
              value={fallback}
              onChange={(e) => setFallback(e.currentTarget.value)}
              onBlur={() => fallback !== settings.FALLBACK_PATTERN && save('FALLBACK_PATTERN', fallback)}
              styles={{ input: MONO }}
            />
          )}
        </Stack>
      </Group>
    </Paper>
  );
}

type RowState = 'set' | 'inherited' | 'suggested' | 'conflict' | 'none';

function PrefixCell({
  row,
  state,
  shown,
  onSave,
  onChangeSuggestion,
}: {
  row: CategoryRow;
  state: RowState;
  shown: string;
  onSave: (prefix: string) => void;
  onChangeSuggestion: (prefix: string) => void;
}) {
  const [value, setValue] = useState(row.prefix ?? '');
  useEffect(() => setValue(row.prefix ?? ''), [row.prefix]);

  if (state === 'suggested' || state === 'conflict') {
    const color = state === 'conflict' ? 'red' : 'yellow.9';
    return (
      <Group gap={8} wrap='nowrap'>
        <TextInput
          w={88}
          size='sm'
          value={shown}
          onChange={(e) => onChangeSuggestion(e.currentTarget.value.toUpperCase())}
          styles={{ input: { ...MONO, color: `var(--mantine-color-${color.replace('.', '-')})`, borderColor: `var(--mantine-color-${color.replace('.', '-')})` } }}
        />
        <Badge size='sm' color={state === 'conflict' ? 'red' : 'yellow'} variant='light'>
          {state}
        </Badge>
      </Group>
    );
  }

  return (
    <Group gap={8} wrap='nowrap'>
      <TextInput
        w={88}
        size='sm'
        value={value}
        placeholder={state === 'inherited' ? (row.effective_prefix ?? '') : ''}
        onChange={(e) => setValue(e.currentTarget.value.toUpperCase())}
        onBlur={() => value !== (row.prefix ?? '') && onSave(value)}
        onKeyDown={(e) => e.key === 'Enter' && e.currentTarget.blur()}
        styles={{
          input: {
            ...MONO,
            ...(state === 'inherited' ? { borderStyle: 'dashed', background: 'var(--mantine-color-default-hover)' } : {}),
          },
        }}
      />
      {state === 'inherited' && (
        <Badge size='sm' color='gray' variant='light'>
          inherited
        </Badge>
      )}
    </Group>
  );
}

function PatternCell({ context, row, onSave }: { context: InvenTreePluginContext; row: CategoryRow; onSave: (pattern: string) => void }) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(row.pattern ?? '');
  const preview = usePreview(context, value || '{seq:1}');

  if (editing) {
    return (
      <TextInput
        size='sm'
        autoFocus
        value={value}
        placeholder='Default'
        error={value && preview && !preview.valid ? preview.error : undefined}
        onChange={(e) => setValue(e.currentTarget.value)}
        onBlur={() => {
          setEditing(false);
          if (value !== (row.pattern ?? '') && (!value || preview?.valid)) onSave(value);
          else setValue(row.pattern ?? '');
        }}
        onKeyDown={(e) => e.key === 'Enter' && e.currentTarget.blur()}
        styles={{ input: MONO }}
      />
    );
  }
  return (
    <Group gap={8} wrap='nowrap'>
      {row.pattern ? (
        <Chip>{row.pattern}</Chip>
      ) : (
        <Text size='sm' c='dimmed'>
          Default
        </Text>
      )}
      <ActionIcon variant='subtle' color='gray' size='sm' onClick={() => setEditing(true)} aria-label='Edit pattern'>
        <IconPencil size={14} />
      </ActionIcon>
    </Group>
  );
}

function CategoryCard({ context, overview, reload }: { context: InvenTreePluginContext; overview: Overview; reload: () => void }) {
  const [search, setSearch] = useState('');
  const [suggestions, setSuggestions] = useState<Record<number, Suggestion> | null>(null);
  const [bulkOpen, setBulkOpen] = useState(false);

  const saveRule = (row: CategoryRow, change: { prefix?: string; pattern?: string }) =>
    context.api
      .post(`${BASE}/category/${row.id}/`, {
        prefix: change.prefix ?? row.prefix ?? '',
        pattern: change.pattern ?? row.pattern ?? '',
      })
      .then(reload)
      .catch((e) => {
        notifications.show({ color: 'red', title: `${row.name} not saved`, message: errorText(e) });
        reload();
      });

  const suggest = () =>
    context.api
      .post(`${BASE}/suggest/`)
      .then((r) => {
        const map: Record<number, Suggestion> = {};
        for (const s of r.data as Suggestion[]) map[s.category_id] = s;
        setSuggestions(map);
        if (!r.data.length) notifications.show({ title: 'Nothing to suggest', message: 'Every category has a prefix.' });
      })
      .catch((e) => notifications.show({ color: 'red', title: 'Suggest failed', message: errorText(e) }));

  // Re-check conflicts when the user edits a suggestion.
  const editSuggestion = (id: number, prefix: string) => {
    if (!suggestions) return;
    const next = { ...suggestions, [id]: { ...suggestions[id], prefix } };
    const used = new Set(overview.categories.filter((c) => c.prefix).map((c) => c.prefix?.toUpperCase()));
    const seen = new Set<string>();
    for (const c of overview.categories) {
      const s = next[c.id];
      if (!s) continue;
      s.conflict = !s.prefix || used.has(s.prefix) || seen.has(s.prefix);
      seen.add(s.prefix);
    }
    setSuggestions(next);
  };

  const apply = () => {
    const prefixes: Record<number, string> = {};
    for (const s of Object.values(suggestions ?? {})) if (!s.conflict) prefixes[s.category_id] = s.prefix;
    context.api
      .post(`${BASE}/apply-prefixes/`, { prefixes })
      .then((r) => {
        notifications.show({ color: 'green', title: `${r.data.saved} prefixes saved`, message: 'Conflicting ones were left out.' });
        setSuggestions(null);
        reload();
      })
      .catch((e) => notifications.show({ color: 'red', title: 'Not saved', message: errorText(e) }));
  };

  const exportMap = () =>
    context.api.get(`${BASE}/export/`).then((r) => {
      const blob = new Blob([JSON.stringify(r.data, null, 2)], { type: 'application/json' });
      const link = document.createElement('a');
      link.href = URL.createObjectURL(blob);
      link.download = 'ipn-prefixes.json';
      link.click();
      URL.revokeObjectURL(link.href);
    });

  const importMap = async (file: File | null) => {
    if (!file) return;
    let data: unknown;
    try {
      data = JSON.parse(await file.text());
    } catch {
      notifications.show({ color: 'red', title: 'Import failed', message: 'The file is not valid JSON.' });
      return;
    }
    try {
      const check = await context.api.post(`${BASE}/import/`, data);
      const unknown: string[] = check.data.unknown_paths;
      const ok = window.confirm(
        `${check.data.matched} categories will get a prefix.` +
          (unknown.length ? `\n${unknown.length} paths match no category and are skipped:\n${unknown.slice(0, 5).join('\n')}` : '') +
          '\n\nApply?',
      );
      if (!ok) return;
      await context.api.post(`${BASE}/import/?apply=1`, data);
      notifications.show({ color: 'green', title: 'Prefixes imported', message: `${check.data.matched} categories updated.` });
      reload();
    } catch (e) {
      notifications.show({ color: 'red', title: 'Import failed', message: errorText(e) });
    }
  };

  const rows = useMemo(() => {
    const term = search.trim().toLowerCase();
    return term ? overview.categories.filter((c) => c.pathstring.toLowerCase().includes(term)) : overview.categories;
  }, [search, overview.categories]);

  const suggestionList = Object.values(suggestions ?? {});
  const conflicts = suggestionList.filter((s) => s.conflict).length;

  return (
    <Paper withBorder radius='md' style={{ overflow: 'hidden' }}>
      <Group justify='space-between' p='md' style={{ borderBottom: '1px solid var(--mantine-color-default-border)' }}>
        <Group gap='md'>
          <Text fw={600}>Categories</Text>
          <TextInput
            size='xs'
            w={240}
            leftSection={<IconSearch size={14} />}
            placeholder='Search categories'
            value={search}
            onChange={(e) => setSearch(e.currentTarget.value)}
          />
        </Group>
        <Group gap='xs' ml='auto'>
          <Button variant='light' leftSection={<IconSparkles size={16} />} onClick={suggest}>
            Suggest prefixes
          </Button>
          <FileButton onChange={importMap} accept='application/json,.json'>
            {(props) => (
              <Button {...props} variant='default' leftSection={<IconUpload size={16} />}>
                Import
              </Button>
            )}
          </FileButton>
          <Button variant='default' leftSection={<IconDownload size={16} />} onClick={exportMap}>
            Export
          </Button>
          <Button leftSection={<IconListCheck size={16} />} onClick={() => setBulkOpen(true)}>
            Assign missing IPNs
          </Button>
        </Group>
      </Group>

      <Table verticalSpacing='sm' horizontalSpacing='md'>
        <Table.Thead bg='var(--mantine-color-default-hover)'>
          <Table.Tr>
            <Table.Th style={HEAD}>CATEGORY</Table.Th>
            <Table.Th style={HEAD}>PREFIX</Table.Th>
            <Table.Th style={HEAD}>PATTERN</Table.Th>
            <Table.Th style={{ ...HEAD, whiteSpace: 'nowrap' }}>NEXT EXAMPLE</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {rows.length === 0 && (
            <Table.Tr>
              <Table.Td colSpan={4}>
                <Text c='dimmed' size='sm'>
                  No categories yet.
                </Text>
              </Table.Td>
            </Table.Tr>
          )}
          {rows.map((row) => {
            const suggestion = suggestions?.[row.id];
            const state: RowState = suggestion
              ? suggestion.conflict
                ? 'conflict'
                : 'suggested'
              : row.prefix
                ? 'set'
                : row.prefix_inherited
                  ? 'inherited'
                  : 'none';
            const bg =
              state === 'conflict'
                ? 'var(--mantine-color-red-light)'
                : state === 'suggested'
                  ? 'var(--mantine-color-yellow-light)'
                  : undefined;
            const example = suggestion
              ? suggestion.conflict
                ? 'Prefix already used'
                : (row.example?.replace(row.effective_prefix ?? '\u0000', suggestion.prefix) ?? '')
              : row.example;
            return (
              <Table.Tr key={row.id} bg={bg}>
                <Table.Td>
                  <Group gap={6} pl={row.level * 24} wrap='nowrap'>
                    {row.level === 0 ? (
                      <IconFolder size={16} color='var(--mantine-color-dimmed)' />
                    ) : (
                      <IconCornerDownRight size={16} color='var(--mantine-color-dimmed)' />
                    )}
                    <Text size='sm' fw={row.level === 0 ? 600 : 400}>
                      {row.name}
                    </Text>
                  </Group>
                </Table.Td>
                <Table.Td>
                  <PrefixCell
                    row={row}
                    state={state}
                    shown={suggestion?.prefix ?? ''}
                    onSave={(prefix) => saveRule(row, { prefix })}
                    onChangeSuggestion={(prefix) => editSuggestion(row.id, prefix)}
                  />
                </Table.Td>
                <Table.Td>
                  <PatternCell context={context} row={row} onSave={(pattern) => saveRule(row, { pattern })} />
                </Table.Td>
                <Table.Td>
                  {example ? (
                    <Text size='sm' style={{ whiteSpace: 'nowrap', ...(state === 'conflict' ? {} : MONO) }} c={state === 'conflict' ? 'red' : undefined}>
                      {example}
                    </Text>
                  ) : (
                    <Text size='sm' c='dimmed' title={row.note ?? undefined} style={{ whiteSpace: 'nowrap' }}>
                      {row.note ? 'No prefix' : '-'}
                    </Text>
                  )}
                </Table.Td>
              </Table.Tr>
            );
          })}
        </Table.Tbody>
      </Table>

      {suggestions && suggestionList.length > 0 && (
        <Group
          justify='space-between'
          px='md'
          py='sm'
          bg='var(--mantine-color-yellow-light)'
          style={{ borderTop: '1px solid var(--mantine-color-yellow-3)' }}
        >
          <Group gap={8}>
            <IconSparkles size={16} color='var(--mantine-color-yellow-9)' />
            <Text size='sm'>
              {suggestionList.length - conflicts} suggested prefixes
              {conflicts > 0 && `, ${conflicts} conflict${conflicts > 1 ? 's' : ''}`}. Nothing is saved until you apply.
            </Text>
          </Group>
          <Group gap='xs'>
            <Button variant='default' onClick={() => setSuggestions(null)}>
              Discard
            </Button>
            <Button onClick={apply} disabled={suggestionList.length === conflicts}>
              Apply suggestions
            </Button>
          </Group>
        </Group>
      )}

      <BulkAssignModal context={context} opened={bulkOpen} onClose={() => setBulkOpen(false)} onDone={reload} />
    </Paper>
  );
}

function SettingsPage({ context }: { context: InvenTreePluginContext }) {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [failed, setFailed] = useState(false);

  const reload = useCallback(() => {
    context.api
      .get(`${BASE}/overview/`)
      .then((r) => setOverview(r.data))
      .catch(() => setFailed(true));
  }, [context.api]);

  useEffect(reload, [reload]);

  if (failed) {
    return <IntegrationWarning urls={false} iface={true} />;
  }
  if (!overview) return <Text c='dimmed'>Loading…</Text>;

  return (
    <Stack gap='lg'>
      <Text size='sm' c='dimmed'>
        Assigns an IPN when a part is saved, using a pattern per category.
      </Text>
      <IntegrationWarning urls={overview.flags.urls} iface={overview.flags.interface} />
      <PatternCard context={context} settings={overview.settings} onSaved={reload} />
      <CategoryCard context={context} overview={overview} reload={reload} />
    </Stack>
  );
}

export function renderPluginSettings(context: InvenTreePluginContext) {
  return <SettingsPage context={context} />;
}

