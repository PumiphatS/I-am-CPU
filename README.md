# I-am-CPU

## Overview

I-am-CPU is a computer science group project that demonstrates
how an assembler processes assembly language and generates
object code.

The project consists of two components:

- A two-pass SIC/XE assembler.
- A custom CPU interpreter.

## Features

- Macro definition and expansion.
- Pass 1: Address calculation and symbol table generation.
- Pass 2: Object code generation.
- Object program generation with H, T, and E records.
- Automatic 30-byte text record limit.
- Custom CPU instruction execution.

## Project Structure

```text
I-am-CPU/
├── main.py
├── macroExpander.py
├── pass1.py
├── pass2.py
├── objectWriter.py
├── blocks.py
├── expressions.py
├── parser.py
├── symtab.py
├── optab.py
├── demo.asm
├── exe/
│   ├── cpu.py
│   └── program.asm
├── tests/
│   ├── test_macro.py
│   ├── test_pass2.py
│   └── README_pass2.md
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation

Create and activate a virtual environment (macOS/Linux):

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the required dependencies:

```bash
python3 -m pip install -r requirements.txt
```

## Running the Assembler

```bash
python3 main.py
```

The assembler reads `demo.asm`, displays each assembly
stage, and generates `demo.obj`.

Example object program:

```text
H^COPY  ^001000^00001A
T^001000^0E^17200B^03200E^0F2008^B410^4F0000
T^001014^06^000000^454F46
E^001000
```

## Running the Custom CPU

```bash
python3 exe/cpu.py
```

The CPU supports ADD, LD, LDI, and SYSCALL instructions.

The sample program adds 42 and 13.

Expected final output:

```text
55
```

## Testing

```bash
PYTHONPATH=. python3 tests/test_macro.py
PYTHONPATH=. python3 tests/test_pass2.py
```

- Macro processor: 6/6 tests passed.
- Pass 2: 7/7 tests passed.
- Assembler demo: Passed.
- Custom CPU demo: Passed.

## Limitations

The assembler currently supports a subset of SIC/XE
instructions. Full addressing mode and relocation support
are not implemented.

The custom CPU operates independently and does not
execute SIC/XE object files.

## Technologies

- Python
- NumPy
- SIC/XE Assembly
- Git and GitHub
