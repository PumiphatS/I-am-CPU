"""Parse expanded SIC/XE source without changing character constants."""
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
        if not s or s.startswith('.'):
            row.comment = s
            continue
        # A period starting a whitespace-delimited token outside quotes is a comment.
        quoted = False
        for i, ch in enumerate(s):
            if ch == "'": quoted = not quoted
            if not quoted and ch == '.' and i and s[i-1].isspace():
                row.comment = s[i:]
                s = s[:i].rstrip()
                break
        if quoted: raise ValueError(f'Line {n}: unclosed quote')
        fields = s.split(None, 1)
        first = fields[0].upper()
        if first.lstrip('+') in OPTAB or first in DIRECTIVES or raw[0].isspace():
            row.opcode = first
            row.operand = fields[1].strip() if len(fields)>1 else ''
        else:
            row.label = first.rstrip(':')
            if not re.fullmatch(r'[A-Z_$][A-Z0-9_$]*', row.label):
                raise ValueError(f'Line {n}: invalid label {first}')
            if len(fields)==1: raise ValueError(f'Line {n}: missing opcode')
            rest = fields[1].split(None, 1)
            row.opcode = rest[0].upper()
            row.operand = rest[1].strip() if len(rest)>1 else ''
    return result
