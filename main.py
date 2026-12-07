
"""SIC/XE assembler driver (Poom)."""

import sys

from pass1 import run_pass1, print_listing
from pass2 import generate_object_code
from optab import OPTAB
from objectWriter import write_object_program
from expressions import evaluate_expression
from littab import normalize_literal
from controlSections import assemble_control_sections
from parser import parse_source


def constant_code(opcode, operand):
    if opcode == "WORD":
        return f"{int(operand) & 0xFFFFFF:06X}"

    body = operand[2:-1]

    if operand.upper().startswith("C'"):
        return "".join(f"{ord(c):02X}" for c in body)

    return body.upper()


def assemble(in_path, out_path):
    with open(in_path) as f:
        source = f.read()

    print("\n========== ORIGINAL SOURCE ==========\n")
    print(source)

    # Control section detection
    has_control_sections = any(
        row.opcode in ("CSECT", "EXTDEF", "EXTREF")
        for row in parse_source(source)
    )

    if has_control_sections:
        print("\n========== CONTROL SECTIONS ==========\n")

        records = assemble_control_sections(
            source,
            out_path
        )

        print("\n========== OBJECT PROGRAM ==========\n")

        for record in records:
            print(record)

        return

    # Pass 1
    print("\n========== PASS 1 ==========\n")

    p1 = run_pass1(source)
    print_listing(p1)

    # Pass 2
    print("\n========== PASS 2 ==========\n")

    print(
        f"{'ADDR':8} {'LABEL':12} {'OPCODE':10} "
        f"{'OPERAND':15} OBJECT CODE"
    )

    lines = []
    mod_addresses = []
    base = None

    for r in p1.lines:
        op = r.opcode

        # BASE directive
        if op == "BASE":
            base, _ = evaluate_expression(
                r.operand,
                p1.symbols,
                r.address
            )

            if not 0 <= base <= 0xFFFFF:
                raise ValueError("Invalid BASE address")

            continue

        # NOBASE directive
        elif op == "NOBASE":
            base = None
            continue

        # Machine instructions
        elif op.lstrip('+') in OPTAB:
            code = generate_object_code(
                op,
                r.operand,
                r.address,
                p1.symtab,
                base,
                p1.symbols,
                p1.literals
            )

            # Modification records for Format 4
            if op.startswith('+'):
                operand = r.operand.strip()

                if operand.startswith('='):
                    operand = normalize_literal(operand)

                    if operand in p1.literals:
                        mod_addresses.append(r.address + 1)

                else:
                    operand = operand.upper()
                    operand = operand.lstrip('#@').strip()

                    if operand.endswith(',X'):
                        operand = operand[:-2].strip()

                    symbol = p1.symbols.get(operand)

                    if symbol is not None and symbol.relative:
                        mod_addresses.append(r.address + 1)

        # Reserved memory
        elif op in ("RESW", "RESB"):
            code = None

        # Constants
        elif op in ("WORD", "BYTE"):
            code = constant_code(op, r.operand)

        # Directives without object code
        elif op in (
            "", "START", "END", "EQU",
            "USE", "LTORG"
        ):
            continue

        else:
            raise ValueError(
                f"Line {r.line_number}: "
                f"Unsupported instruction or directive: {op}"
            )

        lines.append((r.address, code))

        print(
            f"{r.address:06X}   "
            f"{r.label:12} "
            f"{op:10} "
            f"{r.operand:15} "
            f"{code or ''}"
        )

    # Literal object code
    for literal in p1.literals.values():
        lines.append(
            (literal.address, literal.object_code)
        )

        print(
            f"{literal.address:06X}   "
            f"{'*':12} "
            f"{'LITERAL':10} "
            f"{literal.name:15} "
            f"{literal.object_code}"
        )

    # Sort program blocks by address
    lines.sort(key=lambda line: line[0])
    mod_addresses.sort()

    # Object program generation
    write_object_program(
        out_path,
        p1.program_name,
        p1.start_address,
        p1.program_length,
        lines,
        mod_addresses,
        p1.entry_address
    )

    print("\n========== OBJECT PROGRAM ==========\n")

    with open(out_path) as f:
        print(f.read())


if __name__ == "__main__":
    in_path = sys.argv[1] if len(sys.argv) > 1 else "demo.asm"
    out_path = sys.argv[2] if len(sys.argv) > 2 else "demo.obj"

    try:
        assemble(in_path, out_path)

    except (ValueError, OSError) as e:
        print(f"Assembly error: {e}")
        sys.exit(1)

    print(f"Wrote {out_path}")
