"""Client: fetch difficulty, solve the proof-of-work, submit the message."""
import argparse
import json
import socket
import time

import pow

MAX_BITS = 28   # refuse unreasonable work requests


def request(address, payload):
    with socket.create_connection(address, timeout=10) as s:
        s.sendall((json.dumps(payload) + "\n").encode())
        return json.loads(s.makefile("rb").readline())


def send(address, sender, recipient, subject, body):
    bits = request(address, {"command": "difficulty"})["bits"]
    if bits > MAX_BITS:
        raise RuntimeError(f"server demands {bits} bits; refusing")
    timestamp = int(time.time())
    start = time.perf_counter()
    nonce = pow.solve(recipient, subject, body, timestamp, bits)
    print(f"Solved {bits}-bit puzzle: nonce={nonce}, {time.perf_counter() - start:.2f}s")
    return request(address, dict(sender=sender, recipient=recipient, subject=subject,
                                 body=body, timestamp=timestamp, nonce=nonce))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--from", dest="sender", required=True)
    p.add_argument("--to", required=True)
    p.add_argument("--subject", default="")
    p.add_argument("--body", required=True)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=2525)
    a = p.parse_args()
    result = send((a.host, a.port), a.sender, a.to, a.subject, a.body)
    print("Accepted" if result["ok"] else f"Rejected: {result['error']}")
