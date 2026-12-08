"""IPN pattern language.

A pattern is plain text with tokens in braces:

    {prefix}   the category prefix (inherited from the nearest parent that has one)
    {seq:N}    next number in sequence, zero padded to N digits
    {rand:N}   random N-digit number, unique among existing IPNs

Everything else is copied as is. This module has no Django dependency.

New tokens (dates, for example) are added by writing a part class with
``render`` and ``regex`` and registering it in ``_TOKENS``.
"""

from __future__ import annotations

import itertools
import random
import re
from dataclasses import dataclass

MAX_WIDTH = 12


class PatternError(ValueError):
    """The pattern text is not valid."""


class IPNSpaceExhausted(ValueError):
    """Every IPN this pattern can produce for the prefix is already in use."""


@dataclass(frozen=True)
class _Literal:
    text: str

    def render(self, ctx: dict) -> str:
        return self.text

    def regex(self, ctx: dict) -> str:
        return re.escape(self.text)


@dataclass(frozen=True)
class _Prefix:
    def render(self, ctx: dict) -> str:
        return ctx["prefix"]

    def regex(self, ctx: dict) -> str:
        if ctx.get("seq_scope") == "global":
            return ".+?"
        return re.escape(ctx["prefix"])


@dataclass(frozen=True)
class _Seq:
    width: int

    def render(self, ctx: dict) -> str:
        return str(ctx["seq"]).zfill(self.width)

    def regex(self, ctx: dict) -> str:
        return f"(?P<seq>[0-9]{{{self.width}}})"


@dataclass(frozen=True)
class _Rand:
    width: int
    index: int

    def render(self, ctx: dict) -> str:
        return str(ctx["rand"][self.index]).zfill(self.width)

    def regex(self, ctx: dict) -> str:
        return f"[0-9]{{{self.width}}}"


def _width(raw: str, arg: str | None) -> int:
    if arg is None or not arg.isdigit():
        name = raw.partition(":")[0]
        raise PatternError(f"{{{raw}}} needs a width, for example {{{name}:4}}.")
    width = int(arg)
    if not 1 <= width <= MAX_WIDTH:
        raise PatternError(f"Width in {{{raw}}} must be between 1 and {MAX_WIDTH}.")
    return width


def _make_prefix(raw, arg, parts):
    return _Prefix()


def _make_seq(raw, arg, parts):
    if any(isinstance(p, _Seq) for p in parts):
        raise PatternError("A pattern can hold only one {seq:N}.")
    return _Seq(_width(raw, arg))


def _make_rand(raw, arg, parts):
    return _Rand(_width(raw, arg), sum(isinstance(p, _Rand) for p in parts))


_TOKENS = {"prefix": _make_prefix, "seq": _make_seq, "rand": _make_rand}


class IPNPattern:
    def __init__(self, text: str, parts: list):
        self.text = text
        self._parts = parts

    @classmethod
    def parse(cls, text: str) -> IPNPattern:
        parts: list = []
        literal = ""
        i = 0
        while i < len(text):
            char = text[i]
            if char == "}":
                raise PatternError(f"Unmatched }} at position {i + 1}.")
            if char != "{":
                literal += char
                i += 1
                continue
            end = text.find("}", i)
            if end == -1 or "{" in text[i + 1 : end]:
                raise PatternError(f"Unclosed {{ at position {i + 1}.")
            if literal:
                parts.append(_Literal(literal))
                literal = ""
            raw = text[i + 1 : end]
            name, sep, arg = raw.partition(":")
            make = _TOKENS.get(name.strip())
            if make is None:
                raise PatternError(
                    f"Unknown token {{{raw}}}. Use {{prefix}}, {{seq:N}} or {{rand:N}}."
                )
            parts.append(make(raw, arg if sep else None, parts))
            i = end + 1
        if literal:
            parts.append(_Literal(literal))

        if not any(isinstance(p, (_Seq, _Rand)) for p in parts):
            raise PatternError(
                "A pattern needs {seq:N} or {rand:N} so each part gets its own IPN."
            )
        return cls(text, parts)

    @property
    def uses_prefix(self) -> bool:
        return any(isinstance(p, _Prefix) for p in self._parts)

    def generate(
        self,
        prefix: str | None,
        existing,
        rng=None,
        seq_scope: str = "prefix",
        max_attempts: int = 100,
    ) -> str:
        """Return the next free IPN for ``prefix``.

        ``existing`` holds the IPNs already in use. With ``seq_scope="global"``
        one {seq:N} counter is shared by every prefix.
        """
        if self.uses_prefix and not prefix:
            raise PatternError(f"Pattern '{self.text}' needs a prefix.")
        rng = rng or random.Random()
        taken = {ipn.upper() for ipn in existing}
        ctx = {"prefix": prefix, "seq_scope": seq_scope}
        ctx["seq"] = self._next_seq(ctx, taken)
        if self._seq_width and ctx["seq"] >= 10**self._seq_width:
            raise self._exhausted(prefix)

        rands = [p for p in self._parts if isinstance(p, _Rand)]
        for _ in range(max_attempts if rands else 1):
            ctx["rand"] = [rng.randrange(10**r.width) for r in rands]
            candidate = self._render(ctx)
            if candidate.upper() not in taken:
                return candidate

        # Guessing kept colliding: the space is nearly full. Walk it in order.
        for values in itertools.product(*(range(10**r.width) for r in rands)):
            ctx["rand"] = list(values)
            candidate = self._render(ctx)
            if candidate.upper() not in taken:
                return candidate
        raise self._exhausted(prefix)

    def stem(self, prefix: str | None, seq_scope: str = "prefix") -> str:
        """Fixed text every generated IPN starts with; used to narrow DB lookups."""
        text = ""
        for part in self._parts:
            if isinstance(part, _Literal):
                text += part.text
            elif isinstance(part, _Prefix) and seq_scope != "global":
                text += prefix or ""
            else:
                break
        return text

    def _render(self, ctx: dict) -> str:
        return "".join(part.render(ctx) for part in self._parts)

    @property
    def _seq_width(self) -> int | None:
        return next((p.width for p in self._parts if isinstance(p, _Seq)), None)

    def _exhausted(self, prefix: str | None) -> IPNSpaceExhausted:
        where = f" for prefix '{prefix}'" if prefix else ""
        return IPNSpaceExhausted(
            f"Pattern '{self.text}' has no free IPN left{where}. "
            "Widen the {seq:N} or {rand:N} part of the pattern."
        )

    def _matcher(self, ctx: dict) -> re.Pattern:
        return re.compile("".join(part.regex(ctx) for part in self._parts))

    def _next_seq(self, ctx: dict, existing) -> int:
        matcher = re.compile(self._matcher(ctx).pattern, re.IGNORECASE)
        highest = 0
        for ipn in existing:
            match = matcher.fullmatch(ipn)
            if match and "seq" in match.groupdict():
                highest = max(highest, int(match["seq"]))
        return highest + 1
