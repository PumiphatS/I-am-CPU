"""SIC/XE assembler driver (Poom).

Pipeline:
    source.asm -> macro_expander -> Pass 1 -> Pass 2 -> object_writer -> out.obj

Usage:
    python main.py program.asm program.obj
"""

import sys

from macroExpander import expand_source, MacroError
from pass1 import run_pass1, print_listing                     # <-- replace with Sunday's Pass 1 (Which Poom already did)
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

    print("\n========== ORIGINAL SOURCE ==========\n")
    print(source)

    expanded = expand_source(source)

    print("\n========== MACRO EXPANSION ==========\n")
    print(expanded)

    print("\n========== PASS 1 ==========\n")
    p1 = run_pass1(expanded)
    print_listing(p1)
    print("\n========== PASS 2 ==========\n")

    print(f"{'ADDR':8} {'LABEL':12} {'OPCODE':10} "
        f"{'OPERAND':15} OBJECT CODE")        
                               
    lines = []
    for r in p1.lines:
        op = r.opcode
        if op in OPTAB:
            code = generate_object_code(op, r.operand, r.address, p1.symtab)
        elif op in ("RESW", "RESB"):
            code = None                            # no object code; breaks the T record
        elif op in ("WORD", "BYTE"):
            code = constant_code(op, r.operand)
        else:
            continue                               # BASE etc.: no code, no break
        lines.append((r.address, code))

        print(
            f"{r.address:06X}   "
            f"{r.label:12} "
            f"{op:10} "
            f"{r.operand:15} "
            f"{code or ''}"
        )

    mod_addresses = []                             # filled once format 4 exists
    write_object_program(out_path, 
                         p1.program_name, 
                         p1.start_address, 
                         p1.program_length,
                         lines, 
                         mod_addresses, 
                         p1.entry_address
    )   # 4. object program

    print("\n========== OBJECT PROGRAM ==========\n")

    with open(out_path) as f:
        print(f.read())


if __name__ == "__main__":
    in_path = sys.argv[1] if len(sys.argv) > 1 else "demo.asm"
    out_path = sys.argv[2] if len(sys.argv) > 2 else "demo.obj"
    try:
        assemble(in_path, out_path)
    except (MacroError, ValueError) as e:
        print(f"Assembly error: {e}")
        sys.exit(1)
    print(f"Wrote {out_path}")
