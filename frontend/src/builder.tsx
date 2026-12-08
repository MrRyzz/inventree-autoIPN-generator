import { Anchor, Group, NumberInput, SegmentedControl, Stack, Text, TextInput } from '@mantine/core';
import { useState } from 'react';
import { Chip, MONO } from './shared';

/** A pattern the choices can express: <start><separator>{seq|rand:N}. */
export type SimplePattern = {
  start: 'prefix' | 'fixed';
  fixed: string;
  separator: string;
  kind: 'seq' | 'rand';
  digits: number;
};

const SIMPLE = /^(?:(\{prefix\})|([A-Za-z0-9]*))([^A-Za-z0-9{}]*)\{(seq|rand):(\d{1,2})\}$/;

export function parseSimple(pattern: string): SimplePattern | null {
  const match = SIMPLE.exec(pattern.trim());
  if (!match) return null;
  const digits = Number(match[5]);
  if (digits < 1 || digits > 12) return null;
  return {
    start: match[1] ? 'prefix' : 'fixed',
    fixed: match[2] ?? '',
    separator: match[3],
    kind: match[4] as 'seq' | 'rand',
    digits,
  };
}

export function buildPattern(p: SimplePattern): string {
  const start = p.start === 'prefix' ? '{prefix}' : p.fixed;
  return `${start}${p.separator}{${p.kind}:${p.digits}}`;
}

/**
 * Pattern editor: pick the parts, or switch to the text form for anything else.
 * ``fixedOnly`` hides {prefix} (for the fallback pattern).
 */
export function PatternBuilder({
  value,
  onChange,
  error,
  fixedOnly = false,
  label,
}: {
  value: string;
  onChange: (pattern: string) => void;
  error?: string;
  fixedOnly?: boolean;
  label?: string;
}) {
  const simple = parseSimple(value);
  const [asText, setAsText] = useState(!simple || (fixedOnly && simple.start === 'prefix'));
  const parts: SimplePattern = simple ?? { start: fixedOnly ? 'fixed' : 'prefix', fixed: 'PRT', separator: '-', kind: 'seq', digits: 4 };
  const set = (change: Partial<SimplePattern>) => onChange(buildPattern({ ...parts, ...change }));

  if (asText) {
    const canUseChoices = !!simple && !(fixedOnly && simple.start === 'prefix');
    return (
      <Stack gap={8}>
        <TextInput label={label} value={value} onChange={(e) => onChange(e.currentTarget.value)} error={error} styles={{ input: MONO }} />
        <Group gap={6}>
          <Text size='xs' c='dimmed'>
            Variables:
          </Text>
          {!fixedOnly && <Chip>{'{prefix}'}</Chip>}
          <Chip>{'{seq:N}'}</Chip>
          <Chip>{'{rand:N}'}</Chip>
          {canUseChoices ? (
            <Anchor size='sm' onClick={() => setAsText(false)}>
              Use choices
            </Anchor>
          ) : (
            <Text size='xs' c='dimmed'>
              Anything else is literal text.
            </Text>
          )}
        </Group>
      </Stack>
    );
  }

  return (
    <Stack gap={8}>
      {label && (
        <Text size='sm' fw={500}>
          {label}
        </Text>
      )}
      <Group gap='md' align='flex-end'>
        {fixedOnly ? (
          <TextInput
            label='Starts with'
            size='sm'
            w={110}
            value={parts.fixed}
            onChange={(e) => set({ start: 'fixed', fixed: e.currentTarget.value.toUpperCase().replace(/[^A-Z0-9]/g, '') })}
            styles={{ input: MONO, label: { fontWeight: 400, color: 'var(--mantine-color-dimmed)', fontSize: 12 } }}
          />
        ) : (
          <Stack gap={4}>
            <Text size='xs' c='dimmed'>
              Starts with
            </Text>
            <Group gap={6} wrap='nowrap'>
              <SegmentedControl
                size='sm'
                value={parts.start}
                onChange={(v) => set({ start: v as 'prefix' | 'fixed' })}
                data={[
                  { value: 'prefix', label: 'Category prefix' },
                  { value: 'fixed', label: 'Fixed text' },
                ]}
              />
              {parts.start === 'fixed' && (
                <TextInput
                  size='sm'
                  w={90}
                  value={parts.fixed}
                  onChange={(e) => set({ fixed: e.currentTarget.value.toUpperCase().replace(/[^A-Z0-9]/g, '') })}
                  styles={{ input: MONO }}
                />
              )}
            </Group>
          </Stack>
        )}
        <TextInput
          label='Separator'
          size='sm'
          w={64}
          value={parts.separator}
          onChange={(e) => set({ separator: e.currentTarget.value.replace(/[A-Za-z0-9{}]/g, '') })}
          styles={{ input: MONO, label: { fontWeight: 400, color: 'var(--mantine-color-dimmed)', fontSize: 12 } }}
        />
        <Stack gap={4}>
          <Text size='xs' c='dimmed'>
            Number
          </Text>
          <SegmentedControl
            size='sm'
            value={parts.kind}
            onChange={(v) => set({ kind: v as 'seq' | 'rand' })}
            data={[
              { value: 'seq', label: 'Sequential' },
              { value: 'rand', label: 'Random' },
            ]}
          />
        </Stack>
        <NumberInput
          label='Digits'
          size='sm'
          w={76}
          min={1}
          max={12}
          clampBehavior='strict'
          allowDecimal={false}
          value={parts.digits}
          onChange={(v) => typeof v === 'number' && v >= 1 && set({ digits: v })}
          styles={{ label: { fontWeight: 400, color: 'var(--mantine-color-dimmed)', fontSize: 12 } }}
        />
      </Group>
      <Group gap={8}>
        <Text size='xs' c='dimmed'>
          Pattern
        </Text>
        <Chip>{value}</Chip>
        <Anchor size='sm' onClick={() => setAsText(true)}>
          Edit as text
        </Anchor>
      </Group>
      {error && (
        <Text size='xs' c='red'>
          {error}
        </Text>
      )}
    </Stack>
  );
}
