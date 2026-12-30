"""Deterministic UTF-8 byte tokenizer; no downloaded vocabulary or model assets."""

BOS_ID = 256
EOS_ID = 257
VOCAB_SIZE = 258


def encode(text, add_bos=True, add_eos=True):
    if not isinstance(text, str):
        raise TypeError("text must be str")
    tokens = list(text.encode("utf-8"))
    if add_bos:
        tokens.insert(0, BOS_ID)
    if add_eos:
        tokens.append(EOS_ID)
    return tokens


def decode(tokens, skip_special=True):
    data = bytearray()
    for token in tokens:
        token = int(token)
        if 0 <= token <= 255:
            data.append(token)
        elif not skip_special:
            data.extend(f"<{token}>".encode("ascii"))
    return data.decode("utf-8", errors="replace")
