TEXT_RECORD_MAX = 30  # bytes

class TextRecord:
    def __init__(self):
        self.address, self.length, self.content = "", 0, ""

    def is_empty(self):
        return self.length == 0

    def can_add(self, code):
        return self.length + len(code) // 2 <= TEXT_RECORD_MAX

    def is_contiguous(self, loc):
        if self.is_empty():
            return True

        return int(self.address, 16) + self.length == loc

    def add(self, code, loc):
        if not self.content:
            self.address = f"{loc:06X}"
        self.length += len(code) // 2
        self.content += "^" + code

    def render(self):
        return f"T^{self.address}^{self.length:02X}{self.content}"


def header_record(name, start, length):
    return f"H^{name:<6}^{start:06X}^{length:06X}"

def modification_record(address, half_bytes=5):
    return f"M^{address:06X}^{half_bytes:02X}"

def end_record(entry=None):
    return "E" if entry is None else f"E^{entry:06X}"


def write_object_program(path, name, start, length, lines, mod_addresses, entry):
    out = [header_record(name, start, length)]
    text = TextRecord()

    for loc, code in lines:
        if code is None:                      # RESW/RESB: end the current record
            if not text.is_empty():
                out.append(text.render())
            text = TextRecord()
            continue
        if not text.can_add(code) or not text.is_contiguous(loc):
            if not text.is_empty():        
                out.append(text.render())
            text = TextRecord()
        for i in range(0, len(code), TEXT_RECORD_MAX * 2):
            chunk = code[i:i + TEXT_RECORD_MAX * 2]
            chunk_loc = loc + i // 2

            if not text.can_add(chunk) or not text.is_contiguous(chunk_loc):
                if not text.is_empty():
                    out.append(text.render())
                    
                text = TextRecord()

            text.add(chunk, chunk_loc)

    if not text.is_empty():
        out.append(text.render())
    out += [modification_record(a) for a in mod_addresses]
    out.append(end_record(entry))

    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")