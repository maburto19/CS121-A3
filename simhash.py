import hashlib


def simhash(word_pos: dict) -> int:
    """
    word_pos = {word: [positions]}
    len(positions) is the term frequency
    """

    votes = [0] * 64  # make a list of 64 integers initialized to 0
    
    for word, positions in word_pos.items():
        tf = len(positions)
        h = int.from_bytes(hashlib.blake2b(word.encode(), digest_size=8).digest(), "big")
        for b in range(64):
            votes[b] += tf if (h >> b) & 1 else -tf
    return sum(1 << b for b in range(64) if votes[b] > 0)


class NearDuplicates:
    def __init__(self, max_bits=2):
        self.max_bits = max_bits
        self.seen = set()  # fingerprints of the pages we kept

    def is_duplicate(self, word_pos: dict) -> bool:
        if len(word_pos) < 50: #too few distinct words here
            return False

        fp = simhash(word_pos)
        if any((fp ^ other).bit_count() <= self.max_bits for other in self.seen):
            return True
        self.seen.add(fp)
        return False