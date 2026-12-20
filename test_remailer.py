import tempfile
import threading
import time
import unittest

import client
import pow
import remailer


class RemailerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.server = remailer.Remailer(("127.0.0.1", 0), bits=12, data_dir=self.tmp.name)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def make(self, age=0):
        m = dict(sender="alice@secret.example", recipient="bob@example.com",
                 subject="Hi", body="Hello Bob", timestamp=int(time.time()) - age)
        m["nonce"] = pow.solve(m["recipient"], m["subject"], m["body"], m["timestamp"], 12)
        return m

    def post(self, m):
        return client.request(self.server.server_address, m)

    def test_delivery_is_anonymous(self):
        self.assertTrue(self.post(self.make())["ok"])
        [mail] = self.server.outbox.iterdir()
        text = mail.read_text()
        self.assertIn(remailer.REMAILER_ADDRESS, text)
        self.assertNotIn("alice", text)
        self.assertNotIn("127.0.0.1", text)

    def test_replay_rejected(self):
        m = self.make()
        self.post(m)
        self.assertEqual(self.post(m)["error"], "proof already used")

    def test_tampering_rejected(self):
        m = self.make()
        for field, value in [("recipient", "carol@example.com"), ("body", "Buy now")]:
            bad = {**m, field: value}
            # Skip the rare case where the altered message also happens to solve the puzzle.
            h = pow.digest(bad["recipient"], bad["subject"], bad["body"], bad["timestamp"], bad["nonce"])
            if pow.leading_zero_bits(h) < 12:
                self.assertFalse(self.post(bad)["ok"])

    def test_expired_rejected(self):
        self.assertFalse(self.post(self.make(age=7200))["ok"])

    def test_multiple_recipients_and_header_injection_rejected(self):
        m = self.make()
        self.assertFalse(self.post({**m, "recipient": "a@x.com,b@x.com"})["ok"])
        self.assertFalse(self.post({**m, "subject": "Hi\r\nBcc: c@x.com"})["ok"])


if __name__ == "__main__":
    unittest.main()
