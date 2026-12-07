
"""SIC/XE Pass 2 instruction encoder."""

from littab import normalize_literal
from optab import OPTAB

SUPPORTED_INSTRUCTIONS = {
    "LDA", "STA", "STL",
    "LDX", "ADD", "COMP",
    "JEQ", "J", "RSUB",
    "CLEAR", "COMPR", "TIXR",
    "LDS", "LDT", "ADDR", "JLT",
    "LDB", "JSUB", "TD", "RD",
    "STCH", "STX", "LDCH", "WD"
}

REGISTERS = {
    'A': 0,
    'X': 1,
    'L': 2,
    'B': 3,
    'S': 4,
    'T': 5,
    'F': 6,
    'PC': 8,
    'SW': 9
}


def generate_object_code(
    opcode,
    operand='',
    loc=0,
    symtab=None,
    base=None,
    symbols=None,
    literals=None,
    extref=None
):
    symtab = symtab or {}
    symbols = symbols or {}
    literals = literals or {}
    extref = extref or []

    opcode = opcode.upper().strip()

    operand = operand.strip()
    if operand.startswith('='):
        operand = normalize_literal(operand)
    else:
        operand = operand.upper()

    extended = opcode.startswith('+')
    opcode = opcode[1:] if extended else opcode

    if opcode not in SUPPORTED_INSTRUCTIONS:
        raise ValueError(f'Unsupported instruction: {opcode}')

    op, fmt = OPTAB[opcode]

    if extended:
        if fmt != 3:
            raise ValueError(
                'Extended format requires a Format 3 instruction'
            )

        fmt = 4

    # Format 2 instructions
    if fmt == 2:
        regs = [r.strip() for r in operand.split(',')]

        expected = 1 if opcode in ("CLEAR", "TIXR") else 2

        if len(regs) != expected:
            raise ValueError(
                f'{opcode} expects {expected} register(s)'
            )

        if any(r not in REGISTERS for r in regs):
            raise ValueError('Unknown register')

        r1 = REGISTERS[regs[0]]
        r2 = REGISTERS[regs[1]] if expected == 2 else 0

        return f'{op:02X}{r1:X}{r2:X}'

    # RSUB instruction
    if opcode == 'RSUB':
        if operand:
            raise ValueError('RSUB takes no operand')

        if extended:
            return '4F100000'

        return '4F0000'

    # Simple addressing
    n, i = 1, 1

    # Immediate addressing
    if operand.startswith('#'):
        n, i = 0, 1
        operand = operand[1:].strip()

    # Indirect addressing
    elif operand.startswith('@'):
        n, i = 1, 0
        operand = operand[1:].strip()

    # Indexed addressing
    x = 0

    if operand.endswith(',X'):
        if (n, i) != (1, 1):
            raise ValueError(
                'Indexed addressing requires simple mode'
            )

        x = 1
        operand = operand[:-2].strip()

    if not operand:
        raise ValueError('Missing operand')

    first = (op & 0xFC) | (n << 1) | i

    absolute = False

    # Immediate numeric constant
    if (n, i) == (0, 1) and operand.isdecimal():
        target = int(operand)
        absolute = True

    # Literal table lookup
    elif operand.startswith('='):
        if operand not in literals:
            raise ValueError(f'Undefined literal: {operand}')

        target = literals[operand].address

    # External symbol lookup
    elif operand in extref:
        if fmt != 4:
            raise ValueError(
                'External references require Format 4'
            )

        target = 0

    # Symbol table lookup
    else:
        if operand not in symtab:
            raise ValueError(f'Undefined symbol: {operand}')

        target = symtab[operand]

        if operand in symbols:
            absolute = not symbols[operand].relative

    # Format 4 - Extended addressing
    if fmt == 4:
        if not 0 <= target <= 0xFFFFF:
            raise ValueError(
                'Address outside 20-bit range'
            )

        b, p, e = 0, 0, 1

        flags = (
            (x << 3) |
            (b << 2) |
            (p << 1) |
            e
        )

        return f'{first:02X}{flags:X}{target:05X}'

    # Format 3 instructions
    e = 0

    # Direct addressing / absolute value
    if absolute:
        if not 0 <= target <= 4095:
            raise ValueError(
                'Absolute value outside 12-bit range'
            )

        b, p, disp = 0, 0, target

    else:
        offset = target - (loc + 3)

        # PC-relative addressing
        if -2048 <= offset <= 2047:
            b, p = 0, 1
            disp = offset & 0xFFF

        # Base-relative addressing
        elif base is not None and 0 <= target - base <= 4095:
            b, p = 1, 0
            disp = target - base

        else:
            raise ValueError(
                'Displacement out of range; '
                'use BASE or Format 4'
            )

    # Combine xbpe bits
    flags = (
        (x << 3) |
        (b << 2) |
        (p << 1) |
        e
    )

    # Generate final object code
    return f'{first:02X}{flags:X}{disp:03X}'
