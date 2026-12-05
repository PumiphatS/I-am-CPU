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
