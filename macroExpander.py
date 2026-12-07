"""SIC/XE macro preprocessor.

Runs BEFORE Pass 1.  Reads assembly source that may contain macro
definitions and macro calls, and writes plain assembly with every macro
call expanded and every definition removed.

Supported (Beck-style macros):
    NAME    MACRO   &P1,&P2,&P3=default     definition (name in label field)
            ...                             body
            MEND
    NAME    arg1,arg2,P3=value              call (positional + keyword args)

  * &PARAM substitution everywhere in the body
  * labels starting with $ are renamed per expansion ($LOOP -> $AALOOP)
  * macro calls inside macro bodies (nested calls)
  * macro definitions inside macro bodies (defined when the outer macro expands)
  * a label on the call line is moved onto the first expanded line
  * each call is kept in the output as a '.' comment line (like Beck's listing)

Usage:
    python macro_expander.py input.asm output.asm
"""

import re
import sys

MAX_DEPTH = 50

# one token = run of non-space chars, where '...' quoted text may contain spaces
TOKEN = re.compile(r"(?:[^\s']|'[^']*')+")
PARAM_REF = re.compile(r"&[A-Za-z_][A-Za-z0-9_]*")
LOCAL_LABEL = re.compile(r"\$[A-Za-z0-9_]+")


class MacroError(Exception):
    pass


class Macro:
    def __init__(self, name, params, body):
        self.name = name
        self.params = params      # list of (name_without_&, default or None)
        self.body = body          # list of raw source lines


def parse_line(line):
    """Return (label, opcode, operand, comment), or None for blank/comment lines."""
    text = line.rstrip("\r\n")
    if not text.strip() or text.lstrip().startswith("."):
        return None
    tokens = list(TOKEN.finditer(text))
    i = 0
    label = ""
    if not text[0].isspace():
        label = tokens[0].group()
        i = 1
    if i >= len(tokens):
        return label, "", "", ""
    opcode = tokens[i].group()
    i += 1
    operand, comment = "", ""
    if i < len(tokens):
        if tokens[i].group().startswith("."):      # e.g. "RSUB   . return"
            comment = text[tokens[i].start():]
        else:
            operand = tokens[i].group()
            i += 1
            if i < len(tokens):
                comment = text[tokens[i].start():]
    return label, opcode, operand, comment


def split_args(s):
    """Split on commas that are not inside quotes or parentheses."""
    if not s:
        return []
    args, cur, quote, depth = [], "", False, 0
    for ch in s:
        if ch == "'":
            quote = not quote
        elif not quote:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 0:
                args.append(cur)
                cur = ""
                continue
        cur += ch
    args.append(cur)
    return args


def unique_suffix(n):
    """1 -> 'AA', 2 -> 'AB', ... (two letters, like Beck's $AALOOP)."""
    n -= 1
    return chr(ord("A") + (n // 26) % 26) + chr(ord("A") + n % 26)


class Expander:
    def __init__(self, annotate=True):
        self.macros = {}
        self.counter = 0
        self.annotate = annotate

    # ---------- definitions ----------
    def define(self, lines, index, parsed, lineno):
        """lines[index] is the MACRO line. Returns index of the line after MEND."""
        name = parsed[0]
        if not name:
            raise MacroError(f"line {lineno}: MACRO needs a name in the label field")

        params = []
        for p in split_args(parsed[2]):
            p = p.strip()
            if not p:
                continue
            if not p.startswith("&"):
                raise MacroError(f"line {lineno}: parameter '{p}' must start with &")
            pname, _, default = p[1:].partition("=")
            params.append((pname, default if "=" in p else None))

        body, depth, i = [], 1, index + 1
        while i < len(lines):
            p = parse_line(lines[i][1])
            if p and p[1].upper() == "MACRO":
                depth += 1
            elif p and p[1].upper() == "MEND":
                depth -= 1
                if depth == 0:
                    self.macros[name.upper()] = Macro(name, params, body)
                    return i + 1
            body.append(lines[i][1])
            i += 1
        raise MacroError(f"line {lineno}: macro {name} has no MEND")

    # ---------- calls ----------
    def bind(self, macro, operand, lineno):
        values = {pname: default for pname, default in macro.params}
        names = [pname for pname, _ in macro.params]
        position = 0
        for arg in split_args(operand):
            arg = arg.strip()
            key, eq, val = arg.partition("=")
            if eq and key.lstrip("&") in values and re.fullmatch(r"&?[A-Za-z_]\w*", key):
                values[key.lstrip("&")] = val           # keyword argument
            else:
                if position >= len(names):
                    raise MacroError(
                        f"line {lineno}: too many arguments for macro {macro.name}")
                values[names[position]] = arg           # positional argument
                position += 1
        return {k: ("" if v is None else v) for k, v in values.items()}

    def expand_call(self, macro, parsed, lineno, depth):
        label, _, operand, _ = parsed
        values = self.bind(macro, operand, lineno)
        self.counter += 1
        suffix = unique_suffix(self.counter)

        body = []
        for raw in macro.body:
            text = PARAM_REF.sub(lambda m: values.get(m.group()[1:], m.group()), raw)
            had_label = LOCAL_LABEL.match(text) is not None
            text = LOCAL_LABEL.sub(lambda m: "$" + suffix + m.group()[1:], text)
            if had_label:
                # renaming lengthened the label; trim spaces so columns stay aligned
                end = LOCAL_LABEL.match(text).end()
                spaces = len(text[end:]) - len(text[end:].lstrip(" "))
                trim = min(len(suffix), max(spaces - 1, 0))
                text = text[:end] + text[end + trim:]
            body.append((lineno, text))

        result = self.expand(body, depth + 1)

        if label:   # label on the call line goes on the first real statement
            for k, text in enumerate(result):
                p = parse_line(text)
                if p is None:
                    continue
                if p[0]:
                    raise MacroError(
                        f"line {lineno}: label {label} on call, but first line of "
                        f"macro {macro.name} already has label {p[0]}")
                indent = len(text) - len(text.lstrip())
                body_text = text.lstrip()
                result[k] = (label.ljust(indent) if len(label) < indent
                             else label + " ") + body_text
                break
        return result

    # ---------- main loop ----------
    def expand(self, lines, depth=0):
        """lines: list of (lineno, text). Returns list of output text lines."""
        if depth > MAX_DEPTH:
            raise MacroError("macro nesting too deep (recursive macro?)")
        out, i = [], 0
        while i < len(lines):
            lineno, text = lines[i]
            parsed = parse_line(text)
            op = parsed[1].upper() if parsed else ""

            if op == "MACRO":
                i = self.define(lines, i, parsed, lineno)
            elif op == "MEND":
                raise MacroError(f"line {lineno}: MEND without MACRO")
            elif op in self.macros:
                if self.annotate:
                    out.append(". " + text.strip())
                out.extend(self.expand_call(self.macros[op], parsed, lineno, depth))
                i += 1
            else:
                out.append(text.rstrip("\r\n"))
                i += 1
        return out


def expand_source(source, annotate=True):
    lines = list(enumerate(source.splitlines(), start=1))
    return "\n".join(Expander(annotate).expand(lines)) + "\n"


def expand_file(in_path, out_path, annotate=True):
    with open(in_path) as f:
        source = f.read()
    with open(out_path, "w") as f:
        f.write(expand_source(source, annotate))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: python macro_expander.py input.asm output.asm")
        sys.exit(2)
    try:
        expand_file(sys.argv[1], sys.argv[2])
    except MacroError as e:
        print(f"Macro error, {e}")
        sys.exit(1)