"""Evaluate additive SIC/XE expressions; track relocation balance."""
import re

class UnresolvedSymbol(ValueError):
    pass

def evaluate_expression(expression, symbols, current_address):
    s = re.sub(r'\s+', '', expression.upper())
    if not s: raise ValueError('empty expression')
    tokens = re.findall(r'([+-]?)([A-Z_$][A-Z0-9_$]*|0X[0-9A-F]+|[0-9]+|\*)', s)
    if ''.join(a+b for a,b in tokens) != s or any(not a for a,b in tokens[1:]):
        raise ValueError(f'unsupported expression: {expression}')
    value = balance = 0
    for sign, term in tokens:
        factor = -1 if sign == '-' else 1
        if term == '*': v, r = current_address, 1
        elif term.startswith('0X'): v, r = int(term,16), 0
        elif term.isdecimal(): v, r = int(term), 0
        else:
            sym = symbols.get(term)
            if sym is None or sym.address is None: raise UnresolvedSymbol(term)
            v, r = sym.address, int(sym.relative)
        value += factor*v
        balance += factor*r
    if balance not in (0,1): raise ValueError(f'invalid relocation expression: {expression}')
    return value, bool(balance)


# Evaluate WORD expressions containing external symbols
def evaluate_external_word(operand, extref):
    expression = re.sub(r'\s+', '', operand.upper())

    if not re.fullmatch(
        r'[+-]?(?:[A-Z_$][A-Z0-9_$]*|\d+)'
        r'(?:[+-](?:[A-Z_$][A-Z0-9_$]*|\d+))*',
        expression
    ):
        raise ValueError(f'Invalid WORD expression: {operand}')

    terms = re.findall(r'([+-]?)([^+-]+)', expression)

    value = 0
    modifications = []

    for sign, term in terms:
        sign = sign or '+'
        multiplier = -1 if sign == '-' else 1

        # Numeric constant
        if term.isdecimal():
            value += multiplier * int(term)

        # External symbol
        elif term in extref:
            modifications.append((sign, term))

        else:
            raise ValueError(f'Undefined external symbol: {term}')

    if not -0x800000 <= value <= 0xFFFFFF:
        raise ValueError('WORD value outside 24-bit range')

    object_code = f'{value & 0xFFFFFF:06X}'

    return object_code, modifications
