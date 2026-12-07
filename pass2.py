"""Small SIC/XE Pass 2 prototype for the midterm progress report.

Supports Format 2 register instructions and a subset of Format 3
(simple, immediate numeric, indirect, indexed, PC-relative).
Not a complete assembler.
"""

OPTAB = {
    'LDA': (0x00, 3), 'STA': (0x0C, 3), 'STL': (0x14, 3),
    'LDX': (0x04, 3), 'ADD': (0x18, 3), 'COMP': (0x28, 3),
    'JEQ': (0x30, 3), 'J': (0x3C, 3), 'RSUB': (0x4C, 3),
    'CLEAR': (0xB4, 2), 'COMPR': (0xA0, 2), 'TIXR': (0xB8, 2),
}
REGISTERS = {'A': 0, 'X': 1, 'L': 2, 'B': 3, 'S': 4, 'T': 5, 'F': 6, 'PC': 8, 'SW': 9}


def generate_object_code(opcode, operand='', loc=0, symtab=None):
    """Return uppercase hex object code for a supported instruction.

    loc and symbol addresses are integer byte addresses from a mock Pass 1.
    """
    symtab = symtab or {}
    opcode = opcode.upper().strip()
    operand = operand.strip()
    if opcode not in OPTAB:
        raise ValueError(f'Unsupported instruction: {opcode}')
    op, fmt = OPTAB[opcode]

    if fmt == 2:
        regs = [r.strip().upper() for r in operand.split(',') if r.strip()]
        if not regs or len(regs) > 2:
            raise ValueError('Format 2 expects one or two registers')
        if any(r not in REGISTERS for r in regs):
            raise ValueError('Unknown register')
        r1 = REGISTERS[regs[0]]
        r2 = REGISTERS[regs[1]] if len(regs) == 2 else 0
        return f'{op:02X}{r1:X}{r2:X}'

    if opcode == 'RSUB':
        if operand:
            raise ValueError('RSUB takes no operand')
        return '4F0000'

    n, i = 1, 1
    if operand.startswith('#'):
        n, i = 0, 1
        operand = operand[1:]
    elif operand.startswith('@'):
        n, i = 1, 0
        operand = operand[1:]

    x = 0
    if operand.upper().endswith(',X'):
        if (n, i) != (1, 1):
            raise ValueError('Indexed addressing requires simple mode')
        x = 1
        operand = operand[:-2].strip()

    first = (op & 0xFC) | (n << 1) | i
    if not operand:
        raise ValueError('Missing operand')
    if (n, i) == (0, 1) and operand.isdecimal():
        value = int(operand)
        if not 0 <= value <= 4095:
            raise ValueError('Immediate constant outside 12-bit range')
        b, p, disp = 0, 0, value
    else:
        if operand not in symtab:
            raise ValueError(f'Undefined symbol: {operand}')
        target = symtab[operand]
        offset = target - (loc + 3)
        if not -2048 <= offset <= 2047:
            raise ValueError('PC-relative displacement out of range; base-relative not implemented')
        b, p, disp = 0, 1, offset & 0xFFF

    flags = (x << 3) | (b << 2) | (p << 1)  # e=0, Format 3 only
    return f'{first:02X}{flags:X}{disp:03X}'


def main():
    # Mock Pass 1 results, not the real teammate's interface.
    symtab = {'RETADR': 0x0030, 'LENGTH': 0x0033}
    samples = [
        ('COMPR', 'A,S', 0), ('CLEAR', 'X', 0),
        ('STL', 'RETADR', 0), ('LDA', '#5', 3), ('RSUB', '', 6),
    ]
    for op, operand, loc in samples:
        print(f'{op:6} {operand:10} -> {generate_object_code(op, operand, loc, symtab)}')


if __name__ == '__main__':
    main()
