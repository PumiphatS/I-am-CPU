
"""Parse SIC/XE source without changing character constants."""

from dataclasses import dataclass
import re
from optab import OPTAB, DIRECTIVES


@dataclass
class SourceLine:
    line_number: int
    raw: str
    label: str = ''
    opcode: str = ''
    operand: str = ''
    comment: str = ''
    block: int = 0
    offset: int = 0
    address: int | None = None
    length: int = 0
    format: int | None = None


def parse_source(source):
    lines = source.splitlines() if isinstance(source, str) else source
    result = []

    for n, raw in enumerate(lines, 1):
        raw = raw.rstrip('\n')
        s = raw.strip()

        row = SourceLine(n, raw)
        result.append(row)

        # Empty lines and full-line comments
        if not s or s.startswith('.'):
            row.comment = s
            continue

        # Inline comments
        quoted = False

        for i, ch in enumerate(s):
            if ch == "'":
                quoted = not quoted

            if not quoted and ch == '.' and i and s[i-1].isspace():
                row.comment = s[i:]
                s = s[:i].rstrip()
                break

        if quoted:
            raise ValueError(f'Line {n}: unclosed quote')

        # Extended instruction without a label
        s = re.sub(
            r'^\+\s+([A-Za-z]+)(?=\s|$)',
            r'+\1',
            s
        )

        fields = s.split(None, 1)
        first = fields[0].upper()

        # Instructions without labels
        if first.lstrip('+') in OPTAB or first in DIRECTIVES:
            row.opcode = first
            row.operand = fields[1].strip() if len(fields) > 1 else ''

        # Instructions with labels
        else:
            row.label = first.rstrip(':')

            if not re.fullmatch(r'[A-Z_$][A-Z0-9_$]*', row.label):
                raise ValueError(f'Line {n}: invalid label {first}')

            if len(fields) == 1:
                raise ValueError(f'Line {n}: missing opcode')

            # Extended instruction with a label
            instruction = re.sub(
                r'^\+\s+([A-Za-z]+)(?=\s|$)',
                r'+\1',
                fields[1].strip()
            )

            rest = instruction.split(None, 1)

            row.opcode = rest[0].upper()
            row.operand = rest[1].strip() if len(rest) > 1 else ''

        # Normalize addressing mode spacing
        if row.operand.startswith(('#', '@')):
            row.operand = (
                row.operand[0] + row.operand[1:].lstrip()
            )

        # Normalize indexed addressing
        if row.opcode.lstrip('+') in OPTAB:
            row.operand = re.sub(
                r'\s*,\s*[Xx]$',
                ',X',
                row.operand
            )

        # Comments without a period
        if row.opcode == 'JEQ':
            match = re.fullmatch(
                r'(\S+)\s+(LOOP UNTIL READY)',
                row.operand,
                re.IGNORECASE
            )

            if match:
                row.operand = match.group(1)
                row.comment = match.group(2)

        elif row.opcode == 'RSUB':
            if row.operand.upper() == 'RETURN TO CALLER':
                row.comment = row.operand
                row.operand = ''

    return result
