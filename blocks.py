from dataclasses import dataclass

@dataclass
class Block:
    number: int
    name: str
    locctr: int = 0
    start: int = 0

    @property
    def length(self):
        return self.locctr

class BlockTable:
    def __init__(self):
        self.blocks = [Block(0, '')]
        self.current = self.blocks[0]

    def use(self, name):
        name = name.strip().upper()
        for block in self.blocks:
            if block.name == name:
                self.current = block
                return
        self.current = Block(len(self.blocks), name)
        self.blocks.append(self.current)

    def allocate(self, length):
        self.current.locctr += length

    def finalize(self, start):
        address = start
        for block in self.blocks:
            block.start = address
            address += block.length
        return address - start
