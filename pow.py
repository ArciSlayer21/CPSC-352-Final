"""Hashcash-style proof-of-work shared by the client and the remailer."""
import hashlib
import json


def digest(recipient, subject, body, timestamp, nonce):
    # JSON encoding keeps field boundaries unambiguous ("ab"+"c" != "a"+"bc").
    data = json.dumps([recipient, subject, body, timestamp, nonce],
                      separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode("utf-8")).digest()


def leading_zero_bits(h):
    return len(h) * 8 - int.from_bytes(h, "big").bit_length()


def solve(recipient, subject, body, timestamp, bits):
    """Brute-force a nonce. Expected work: about 2**bits hashes."""
    nonce = 0
    while leading_zero_bits(digest(recipient, subject, body, timestamp, nonce)) < bits:
        nonce += 1
    return nonce
