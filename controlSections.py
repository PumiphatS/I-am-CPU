
"""Manage SIC/XE control sections."""

from pass2 import generate_object_code
from expressions import evaluate_external_word, evaluate_expression
from objectWriter import build_object_records
from optab import OPTAB
from littab import normalize_literal
from pass1 import run_pass1
from dataclasses import dataclass, field
from parser import parse_source


@dataclass
class ControlSection:
    name: str
    source_lines: list[str] = field(default_factory=list)
    extdef: list[str] = field(default_factory=list)
    extref: list[str] = field(default_factory=list)

    @property
    def source(self):
        return "\n".join(self.source_lines)


# Separate source into control sections
def split_control_sections(source):
    sections = []
    current = ControlSection("NONAME")
    sections.append(current)

    for row in parse_source(source):

        # Main control section
        if row.opcode == "START":
            current.name = row.label or "NONAME"
            current.source_lines.append(row.raw)

        # New control section
        elif row.opcode == "CSECT":
            if not row.label:
                raise ValueError("CSECT requires a section name")

            if any(s.name == row.label for s in sections):
                raise ValueError(
                    f"Duplicate control section: {row.label}"
                )

            current = ControlSection(row.label)
            sections.append(current)

            current.source_lines.append(
                f"{row.label} START 0"
            )

        # External definitions
        elif row.opcode == "EXTDEF":
            add_external_symbols(current.extdef, row.operand)

        # External references
        elif row.opcode == "EXTREF":
            add_external_symbols(current.extref, row.operand)

        # Regular source lines
        else:
            current.source_lines.append(row.raw)

    return sections


# Store unique external symbols
def add_external_symbols(table, operand):
    symbols = operand.upper().split(",")

    for symbol in symbols:
        symbol = symbol.strip()

        if not symbol:
            raise ValueError("Missing external symbol")

        if symbol not in table:
            table.append(symbol)

# Run Pass 1 independently for each control section
def run_section_pass1(sections):
    results = []
    entry_symbol = ""

    for section in sections:
        for row in parse_source(section.source):
            if row.opcode == "END":
                entry_symbol = row.operand

    for index, section in enumerate(sections):
        source_lines = []

        for row in parse_source(section.source):
            if row.opcode != "END":
                source_lines.append(row.raw)

        # Entry point belongs to the first section
        if index == 0 and entry_symbol:
            source_lines.append(f"END {entry_symbol}")
        else:
            source_lines.append("END")

        source = "\n".join(source_lines)
        result = run_pass1(source)

        results.append((section, result))

    return results


# Assemble an independent control section
def assemble_section(section, result, is_first=False):
    lines = []
    external_mods = []
    base = None

    # Validate external symbols
    for symbol in section.extdef:
        if symbol not in result.symbols:
            raise ValueError(
                f"Undefined external definition: {symbol}"
            )

        if not result.symbols[symbol].relative:
            raise ValueError(
                f"External definition must be relative: {symbol}"
            )

    for symbol in section.extref:
        if symbol in result.symtab:
            raise ValueError(
                f"External reference conflicts with local symbol: {symbol}"
            )

    for row in result.lines:
        op = row.opcode
        operand = row.operand

        # BASE directive
        if op == "BASE":
            base, _ = evaluate_expression(
                operand, result.symbols, row.address
            )

            if not 0 <= base <= 0xFFFFF:
                raise ValueError("Invalid BASE address")

            continue

        # NOBASE directive
        elif op == "NOBASE":
            base = None
            continue

        # Machine instructions
        elif op.lstrip("+") in OPTAB:
            code = generate_object_code(
                op,
                operand,
                row.address,
                result.symtab,
                base,
                result.symbols,
                result.literals,
                section.extref
            )

            # Format 4 modification records
            if op.startswith("+"):
                target = operand.strip()

                if target.startswith("="):
                    target = normalize_literal(target)

                    if target in result.literals:
                        external_mods.append(
                            (row.address + 1, 5, section.name, "+")
                        )

                else:
                    target = target.upper()
                    target = target.lstrip("#@").strip()

                    if target.endswith(",X"):
                        target = target[:-2].strip()

                    # External symbol
                    if target in section.extref:
                        external_mods.append(
                            (row.address + 1, 5, target, "+")
                        )

                    # Local relative symbol
                    elif target in result.symbols:
                        symbol = result.symbols[target]

                        if symbol.relative:
                            external_mods.append(
                                (row.address + 1, 5, section.name, "+")
                            )

        # WORD expressions
        elif op == "WORD":
            code, modifications = evaluate_external_word(
                operand,
                section.extref
            )

            for sign, symbol in modifications:
                external_mods.append(
                    (row.address, 6, symbol, sign)
                )

        # BYTE constants
        elif op == "BYTE":
            body = operand[2:-1]

            if operand.upper().startswith("C'"):
                code = body.encode("ascii").hex().upper()
            else:
                code = body.upper()

        # Reserved memory
        elif op in ("RESW", "RESB"):
            code = None

        # Assembler directives
        elif op in (
            "", "START", "END", "EQU", "USE", "LTORG"
        ):
            continue

        else:
            raise ValueError(f"Unsupported instruction: {op}")

        lines.append((row.address, code))

    # Literal object codes
    for literal in result.literals.values():
        lines.append(
            (literal.address, literal.object_code)
        )

    lines.sort(key=lambda line: line[0])
    external_mods.sort(key=lambda mod: mod[0])

    # Only the first section has an execution address
    entry = result.entry_address if is_first else None

    return build_object_records(
        result.program_name,
        result.start_address,
        result.program_length,
        lines,
        [],
        entry,
        extdef=section.extdef,
        extref=section.extref,
        symtab=result.symtab,
        external_mods=external_mods
    )

# Assemble all control sections
def assemble_control_sections(source, out_path):
    sections = split_control_sections(source)
    results = run_section_pass1(sections)

    records = []

    for index, (section, result) in enumerate(results):
        section_records = assemble_section(
            section,
            result,
            is_first=(index == 0)
        )

        records.extend(section_records)

    with open(out_path, "w") as f:
        f.write("\n".join(records) + "\n")

    return records