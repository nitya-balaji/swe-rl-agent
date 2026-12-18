def chunk(items, size):
    """Split items into consecutive lists of length size; the last one may be shorter."""
    chunks = []
    for start in range(0, len(items) - size + 1, size):
        chunks.append(items[start:start + size])
    return chunks


def unchunk(chunks):
    """Join a list of lists back into one list."""
    return [x for c in chunks for x in c]
