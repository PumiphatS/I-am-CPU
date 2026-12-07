from dataclasses import dataclass

@dataclass
class Symbol:
    name: str
    block: int | None
    offset: int
    line_number: int
    relative: bool = True
    address: int | None = None

class SymbolTable:
    def __init__(self):
        self.symbols = {}

    def define(self, name, block, offset, line_number):
        if name in self.symbols:
            raise ValueError(f'Line {line_number}: duplicate symbol {name}; first defined on line {self.symbols[name].line_number}')
        self.symbols[name] = Symbol(name, block, offset, line_number)

    def finalize(self, blocks):
        for symbol in self.symbols.values():
            if symbol.block is not None:
                symbol.address = blocks[symbol.block].start + symbol.offset

    def addresses(self):
        return {name: symbol.address for name, symbol in self.symbols.items()}
