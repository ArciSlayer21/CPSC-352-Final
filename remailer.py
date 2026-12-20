"""Anonymous remailer: one JSON request per line over TCP."""
import argparse
import json
import re
import socketserver
import threading
import time
import uuid
from email.message import EmailMessage
from email.utils import formatdate
from pathlib import Path

import pow

REMAILER_ADDRESS = "anonymous@remailer.example"
ADDRESS = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")
MAX_REQUEST = 64 * 1024   # bytes
MAX_AGE = 3600            # seconds a proof stays valid
MAX_SKEW = 120            # tolerated client clock drift into the future


class Rejected(Exception):
    pass


class Remailer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, bits=20, data_dir="data"):
        self.bits = bits
        self.data = Path(data_dir)
        self.outbox = self.data / "outbox"
        self.outbox.mkdir(parents=True, exist_ok=True)
        self.spent_file = self.data / "spent.txt"
        self.spent = set(self.spent_file.read_text().split()) if self.spent_file.exists() else set()
        self.lock = threading.Lock()
        super().__init__(address, Handler)

    def process(self, req, peer):
        try:
            sender, rcpt, subject, body = (req[k] for k in ("sender", "recipient", "subject", "body"))
            timestamp, nonce = req["timestamp"], req["nonce"]
        except (KeyError, TypeError):
            raise Rejected("missing field")
        if not all(isinstance(x, str) for x in (sender, rcpt, subject, body)):
            raise Rejected("text fields must be strings")
        if type(timestamp) is not int or type(nonce) is not int or not 0 <= nonce < 2**64:
            raise Rejected("bad timestamp or nonce")
        # Exactly one recipient, so one proof can never pay for many deliveries.
        if not ADDRESS.fullmatch(rcpt) or not ADDRESS.fullmatch(sender):
            raise Rejected("invalid address")
        if len(subject) > 200 or not all(c.isprintable() for c in subject):
            raise Rejected("invalid subject")
        if not -MAX_SKEW <= time.time() - timestamp <= MAX_AGE:
            raise Rejected("proof expired or dated in the future")

        h = pow.digest(rcpt, subject, body, timestamp, nonce)   # one hash to verify
        if pow.leading_zero_bits(h) < self.bits:
            raise Rejected("insufficient proof-of-work")

        with self.lock:   # check and record atomically to stop replays
            if h.hex() in self.spent:
                raise Rejected("proof already used")
            self.deliver(rcpt, subject, body)
            self.spent.add(h.hex())
            with self.spent_file.open("a") as f:
                f.write(h.hex() + "\n")
            # Private operator log: the remailer knows the sender, the recipient never does.
            with (self.data / "private.log").open("a") as f:
                f.write(json.dumps({"time": int(time.time()), "sender": sender,
                                    "ip": peer, "recipient": rcpt}) + "\n")

    def deliver(self, rcpt, subject, body):
        """Simulated delivery. Builds a NEW message, copying nothing that identifies the sender."""
        msg = EmailMessage()
        msg["From"] = REMAILER_ADDRESS
        msg["To"] = rcpt
        msg["Subject"] = subject
        msg["Date"] = formatdate(usegmt=True)
        msg.set_content(body)
        (self.outbox / f"{uuid.uuid4().hex}.eml").write_bytes(bytes(msg))


class Handler(socketserver.StreamRequestHandler):
    timeout = 10

    def reply(self, **data):
        self.wfile.write((json.dumps(data) + "\n").encode())

    def handle(self):
        try:
            line = self.rfile.readline(MAX_REQUEST + 1)
            if len(line) > MAX_REQUEST:
                raise Rejected("request too large")
            req = json.loads(line)
            if req == {"command": "difficulty"}:
                return self.reply(ok=True, bits=self.server.bits)
            self.server.process(req, self.client_address[0])
            self.reply(ok=True)
        except Rejected as e:
            self.reply(ok=False, error=str(e))
        except (ValueError, RecursionError):
            self.reply(ok=False, error="malformed request")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=2525)
    p.add_argument("--bits", type=int, default=20)
    a = p.parse_args()
    with Remailer((a.host, a.port), a.bits) as server:
        print(f"Remailer on {a.host}:{a.port}, difficulty {a.bits} bits")
        server.serve_forever()
