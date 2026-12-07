"""SIC/XE assembler driver (Poom).

Pipeline:
    source.asm -> macro_expander -> Pass 1 -> Pass 2 -> object_writer -> out.obj

Usage:
    python main.py program.asm program.obj
"""

import sys

from macroExpander import expand_source, MacroError
from pass1_stub import pass1                       # <-- replace with Sunday's Pass 1
from pass2 import generate_object_code, OPTAB      # Sicheng's Pass 2
from objectWriter import write_object_program     # Poom's writer


def constant_code(opcode, operand):
    """Object code for WORD / BYTE.

    TEMPORARY: this belongs in Sicheng's Pass 2. Remove it from here once
    his generate_object_code handles WORD and BYTE.
    """
    if opcode == "WORD":
        return f"{int(operand) & 0xFFFFFF:06X}"
    body = operand[2:-1]
    if operand.upper().startswith("C'"):
        return "".join(f"{ord(c):02X}" for c in body)
    return body.upper()                            # X'...'


def assemble(in_path, out_path):
    with open(in_path) as f:
        source = f.read()

    expanded = expand_source(source)               # 1. macros
    p1 = pass1(expanded.splitlines())              # 2. Pass 1

    lines = []                                     # 3. Pass 2
    for r in p1["records"]:
        op = r["opcode"]
        if op in OPTAB:
            code = generate_object_code(op, r["operand"], r["loc"], p1["symtab"])
        elif op in ("RESW", "RESB"):
            code = None                            # no object code; breaks the T record
        elif op in ("WORD", "BYTE"):
            code = constant_code(op, r["operand"])
        else:
            continue                               # BASE etc.: no code, no break
        lines.append((r["loc"], code))

    mod_addresses = []                             # filled once format 4 exists
    write_object_program(out_path, p1["name"], p1["start"], p1["length"],
                         lines, mod_addresses, p1["entry"])   # 4. object program


if __name__ == "__main__":
    in_path = sys.argv[1] if len(sys.argv) > 1 else "sample.asm"
    out_path = sys.argv[2] if len(sys.argv) > 2 else "sample.obj"
    try:
        assemble(in_path, out_path)
    except (MacroError, ValueError) as e:
        print(f"Assembly error: {e}")
        sys.exit(1)
    print(f"Wrote {out_path}")
