
"""Pass 1 API and standalone command-line runner."""

from dataclasses import dataclass, asdict
from pathlib import Path
import argparse
import json
import re

from parser import SourceLine, parse_source
from optab import OPTAB
from blocks import Block, BlockTable
from symtab import Symbol, SymbolTable
from expressions import evaluate_expression, UnresolvedSymbol
from littab import Literal, LiteralTable


@dataclass
class Pass1Result:
    program_name: str
    start_address: int
    program_length: int
    entry_address: int
    lines: list[SourceLine]
    symtab: dict[str, int]
    blocks: list[Block]
    symbols: dict[str, Symbol]
    literals: dict[str, Literal]


def instruction_length(row):
    op = row.opcode

    # Machine instructions
    if op.lstrip('+') in OPTAB:
        fmt = OPTAB[op.lstrip('+')][1]

        if op.startswith('+'):
            if fmt != 3:
                raise ValueError(
                    'extended format requires a format 3 instruction'
                )

            fmt = 4

        row.format = fmt
        return fmt

    # WORD directive
    if op == 'WORD':
        if not row.operand:
            raise ValueError('WORD needs an operand')

        return 3

    # BYTE directive
    if op == 'BYTE':
        match = re.fullmatch(
            r"([CXcx])'([^']*)'", row.operand
        )

        if not match:
            raise ValueError("BYTE requires C'...' or X'...'")

        kind, value = match.groups()

        if kind.upper() == 'C':
            try:
                return len(value.encode('ascii'))

            except UnicodeEncodeError:
                raise ValueError(
                    'BYTE character constant must be ASCII'
                ) from None

        if len(value) % 2 or not re.fullmatch(
            '[0-9A-Fa-f]+', value
        ):
            raise ValueError(
                'invalid hexadecimal BYTE constant'
            )

        return len(value) // 2

    # Reserved memory
    if op in ('RESW', 'RESB'):
        if not re.fullmatch(r'\d+', row.operand):
            raise ValueError(
                f'{op} requires a nonnegative decimal integer'
            )

        return int(row.operand) * (
            3 if op == 'RESW' else 1
        )

    # Directives without object code
    if op in (
        'START', 'END', 'USE', 'EQU',
        'BASE', 'NOBASE', 'LTORG'
    ):
        return 0

    # Unsupported directives
    if op in (
        'ORG', 'CSECT', 'EXTDEF',
        'EXTREF', 'MACRO', 'MEND'
    ):
        raise ValueError(
            f'{op} is not implemented in this Pass 1 version'
        )

    raise ValueError(f'unknown opcode {op}')


def run_pass1(source):
    lines = parse_source(source)

    blocks = BlockTable()
    table = SymbolTable()
    littab = LiteralTable()

    start = 0
    name = 'NONAME'
    pending = {}

    seen = ended = False
    end_row = None

    for row in lines:
        if not row.opcode:
            continue

        try:
            if ended:
                raise ValueError('source after END')

            op = row.opcode

            # START directive
            if op == 'START':
                if seen:
                    raise ValueError('START must be first')

                if not re.fullmatch(
                    r'(?:0[xX])?[0-9A-Fa-f]+',
                    row.operand
                ):
                    raise ValueError(
                        'START needs hexadecimal address'
                    )

                start = int(row.operand, 16)
                name = row.label or name

            seen = True

            # Current program block and LOCCTR
            row.block = blocks.current.number
            row.offset = blocks.current.locctr

            # EQU directive
            if op == 'EQU' and not row.label:
                raise ValueError('EQU requires a label')

            # Symbol table
            if row.label and op != 'START':
                table.define(
                    row.label,
                    None if op == 'EQU' else row.block,
                    row.offset,
                    row.line_number
                )

                if op == 'EQU':
                    pending[row.label] = row

            # Collect literals
            if row.operand.startswith('='):
                if op.lstrip('+') not in OPTAB:
                    raise ValueError(
                        'Literal requires a machine instruction'
                    )

                literal = littab.add(row.operand)
                row.operand = literal.name

            elif row.operand.lstrip('#@').startswith('='):
                raise ValueError(
                    'Unsupported literal addressing mode'
                )

            # Update LOCCTR
            row.length = instruction_length(row)
            blocks.allocate(row.length)

            # USE directive
            if op == 'USE':
                blocks.use(row.operand)

            # LTORG directive
            if op == 'LTORG':
                if row.operand:
                    raise ValueError('LTORG takes no operand')

                littab.allocate(blocks)

            # END directive
            if op == 'END':
                littab.allocate(blocks)

                ended = True
                end_row = row

        except ValueError as exc:
            if str(exc).startswith('Line '):
                raise

            raise ValueError(
                f'Line {row.line_number}: {exc}'
            ) from None

    # Allocate remaining literals at end of source
    if not ended:
        littab.allocate(blocks)

    # Calculate program block addresses
    length = blocks.finalize(start)

    if start >= 0x100000 or start + length > 0x100000:
        raise ValueError(
            'Program exceeds SIC/XE 20-bit address space'
        )

    # Finalize symbol and literal addresses
    table.finalize(blocks.blocks)
    littab.finalize(blocks.blocks)

    # Calculate final instruction addresses
    for row in lines:
        if row.opcode:
            row.address = (
                blocks.blocks[row.block].start
                + row.offset
            )

    # Resolve EQU expressions
    while pending:
        progress = False

        for label, row in list(pending.items()):
            try:
                value, relative = evaluate_expression(
                    row.operand,
                    table.symbols,
                    row.address
                )

            except UnresolvedSymbol:
                continue

            except ValueError as exc:
                raise ValueError(
                    f'Line {row.line_number}: {exc}'
                ) from None

            symbol = table.symbols[label]

            symbol.address = value
            symbol.relative = relative
            symbol.offset = value

            del pending[label]
            progress = True

        if not progress:
            raise ValueError(
                'Unresolved or circular EQU: '
                + ', '.join(pending)
            )

    # Entry address
    entry = start

    if end_row is not None and end_row.operand:
        try:
            entry, _ = evaluate_expression(
                end_row.operand,
                table.symbols,
                end_row.address
            )

        except ValueError as exc:
            raise ValueError(
                f'Line {end_row.line_number}: '
                f'invalid END operand: {exc}'
            ) from None

    if not 0 <= entry < 0x100000:
        raise ValueError(
            'Entry address outside SIC/XE address space'
        )

    return Pass1Result(
        name,
        start,
        length,
        entry,
        lines,
        table.addresses(),
        blocks.blocks,
        table.symbols,
        littab.literals
    )


def print_listing(result):
    print('PASS 1 COMPLETED')

    print(
        f'Program name: {result.program_name}\n'
        f'Start address: {result.start_address:06X}\n'
        f'Program length: {result.program_length:06X}\n'
        f'Entry address: {result.entry_address:06X}'
    )

    # Intermediate listing
    print('\nINTERMEDIATE LISTING')
    print('ADDR    BLK  LABEL       OPCODE    OPERAND')

    for row in result.lines:
        if row.address is not None:
            print(
                f'{row.address:06X}  '
                f'{row.block:3}  '
                f'{row.label:11} '
                f'{row.opcode:9} '
                f'{row.operand}'
            )

    # Symbol table
    print('\nSYMBOL TABLE')

    for name, symbol in result.symbols.items():
        print(
            f'{name:12} '
            f'{symbol.address:06X}  '
            f'{"REL" if symbol.relative else "ABS"}'
        )

    # Literal table
    print('\nLITERAL TABLE')

    if not result.literals:
        print('No literals')

    else:
        print('LITERAL      ADDRESS  BLK  LENGTH  OBJECT CODE')

        for literal in result.literals.values():
            print(
                f'{literal.name:12} '
                f'{literal.address:06X}   '
                f'{literal.block:3}  '
                f'{literal.length:6}  '
                f'{literal.object_code}'
            )

    # Program blocks
    print('\nPROGRAM BLOCKS')

    for b in result.blocks:
        print(
            f'{b.number:2} '
            f'{b.name or "DEFAULT":12} '
            f'{b.start:06X} '
            f'{b.length:06X}'
        )


def main():
    cli = argparse.ArgumentParser(
        description='Run SIC/XE Pass 1 on assembly source'
    )

    cli.add_argument('source', type=Path)

    cli.add_argument(
        '--json',
        type=Path,
        help='Optional intermediate data export'
    )

    args = cli.parse_args()

    try:
        result = run_pass1(args.source.read_text())

        print_listing(result)

        if args.json:
            args.json.write_text(
                json.dumps(asdict(result), indent=2) + '\n'
            )

    except (ValueError, OSError) as exc:
        cli.exit(1, f'Pass 1 error: {exc}\n')


if __name__ == '__main__':
    main()
