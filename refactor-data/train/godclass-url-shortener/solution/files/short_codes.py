"""Base62 short-code generation."""

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
# Offset so the first generated code is the first three-character one ("100").
_FIRST_CODE_OFFSET = len(ALPHABET) ** 2 - 1


def encode_base62(number):
    """Return number written in base62 using ALPHABET (most significant first)."""
    digits = []
    while number > 0:
        number, remainder = divmod(number, len(ALPHABET))
        digits.append(ALPHABET[remainder])
    return "".join(reversed(digits))


class CodeSequence:
    """Hands out sequential base62 codes, skipping codes already taken."""

    def __init__(self, counter=0):
        self.counter = counter

    def next_code(self, is_taken):
        """Advance the counter until it yields a code for which is_taken is False."""
        while True:
            self.counter += 1
            code = encode_base62(self.counter + _FIRST_CODE_OFFSET)
            if not is_taken(code):
                return code
