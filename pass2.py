
"""SIC/XE Pass 2 instruction encoder.

Supports a subset of Format 2 and Format 3 instructions,
including simple, immediate numeric, indirect, indexed,
and PC-relative addressing.

Uses the shared OPTAB and symbol addresses from Pass 1.
"""

from optab import OPTAB

SUPPORTED_INSTRUCTIONS = {
    "LDA", "STA", "STL",
    "LDX", "ADD", "COMP",
    "JEQ", "J", "RSUB",
    "CLEAR", "COMPR", "TIXR",
    "LDS", "LDT", "ADDR", "JLT"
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


def generate_object_code(opcode, operand='', loc=0, symtab=None):
    """Return uppercase hex object code for a supported instruction.

    loc and symbol addresses are integer byte addresses from Pass 1.
    """

    symtab = symtab or {}
    opcode = opcode.upper().strip()
    operand = operand.upper().strip()

    if opcode not in SUPPORTED_INSTRUCTIONS:
        raise ValueError(f'Unsupported instruction: {opcode}')

    op, fmt = OPTAB[opcode]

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

        return '4F0000'

    # Format 3 addressing modes
    n, i = 1, 1

    if operand.startswith('#'):
        n, i = 0, 1
        operand = operand[1:]

    elif operand.startswith('@'):
        n, i = 1, 0
        operand = operand[1:]

    # Indexed addressing
    x = 0

    if operand.endswith(',X'):
        if (n, i) != (1, 1):
            raise ValueError(
                'Indexed addressing requires simple mode'
            )

        x = 1
        operand = operand[:-2].strip()

    # Combine opcode with n and i bits
    first = (op & 0xFC) | (n << 1) | i

    if not operand:
        raise ValueError('Missing operand')

    # Immediate numeric addressing
    if (n, i) == (0, 1) and operand.isdecimal():
        value = int(operand)

        if not 0 <= value <= 4095:
            raise ValueError(
                'Immediate constant outside 12-bit range'
            )

        b, p, disp = 0, 0, value

    # PC-relative addressing
    else:
        if operand not in symtab:
            raise ValueError(f'Undefined symbol: {operand}')

        target = symtab[operand]

        offset = target - (loc + 3)

        if not -2048 <= offset <= 2047:
            raise ValueError(
                'PC-relative displacement out of range; '
                'base-relative not implemented'
            )

        b, p, disp = 0, 1, offset & 0xFFF

    # Combine xbpe bits (e = 0 for Format 3)
    flags = (x << 3) | (b << 2) | (p << 1)

    return f'{first:02X}{flags:X}{disp:03X}'
