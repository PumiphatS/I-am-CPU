
"""SIC/XE literal table."""

from dataclasses import dataclass
import re


@dataclass
class Literal:
    name: str
    object_code: str
    length: int
    block: int | None = None
    offset: int | None = None
    address: int | None = None


def normalize_literal(operand):
    operand = operand.strip()

    match = re.fullmatch(r"=([CXcx])'([^']*)'", operand)

    if not match:
        raise ValueError(f'Invalid literal: {operand}')

    kind, value = match.groups()
    kind = kind.upper()

    if kind == 'X':
        value = value.upper()

    return f"={kind}'{value}'"


class LiteralTable:
    def __init__(self):
        self.literals = {}

    # Add a literal to LITTAB
    def add(self, operand):
        name = normalize_literal(operand)

        if name in self.literals:
            return self.literals[name]

        kind = name[1]
        value = name[3:-1]

        # Character literal
        if kind == 'C':
            try:
                object_code = value.encode('ascii').hex().upper()

            except UnicodeEncodeError:
                raise ValueError(
                    'Literal must contain ASCII characters'
                ) from None

        # Hexadecimal literal
        else:
            if len(value) % 2 or not re.fullmatch(
                r'[0-9A-F]+', value
            ):
                raise ValueError(
                    f'Invalid hexadecimal literal: {name}'
                )

            object_code = value

        literal = Literal(
            name,
            object_code,
            len(object_code) // 2
        )

        self.literals[name] = literal

        return literal

    # Allocate literals at LTORG or END
    def allocate(self, blocks):
        allocated = []

        for literal in self.literals.values():
            if literal.block is not None:
                continue

            literal.block = blocks.current.number
            literal.offset = blocks.current.locctr

            blocks.allocate(literal.length)

            allocated.append(literal)

        return allocated

    # Calculate final literal addresses
    def finalize(self, blocks):
        for literal in self.literals.values():
            if literal.block is not None:
                literal.address = (
                    blocks[literal.block].start
                    + literal.offset
                )

    # Return literal addresses
    def addresses(self):
        return {
            name: literal.address
            for name, literal in self.literals.items()
        }
