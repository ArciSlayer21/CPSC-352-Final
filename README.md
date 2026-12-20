# Anonymous Remailer with Proof-of-Work
CPSC 352-04 | Fall 2026 | California State University, Fullerton

## Team members and contributions
Complete these descriptions as a group before submission.

## Team Member Contributions

- **Alexander Arciniega** — Verified code functionality, assisted with the development of the presentation script, and contributed to the video presentation.

- **Charlie Romo Sanchez** — Assisted with functional testing of the implementation and contributed to the video presentation.

- **Dino Rozac** — Reviewed and verified code functionality, revised and refined the written report, assisted with the development of the presentation script, and contributed to the video presentation.

- **Ethan Huang** — Developed the primary code implementation, conducted functional testing, assisted with the preparation of the written report, and contributed to the video presentation.

- **Nathan Koh** — Contributed to the initial planning and development of the project, assisted with functional testing of the implementation, and contributed to the video presentation.

## Requirements
Python 3.8 or later; standard library only. No external packages or SMTP service are needed. Extract the source files into one folder. Run the commands from that folder. On Windows, use `py` instead of `python` if necessary.

## Run the demonstration
Terminal 1 (keep running):

```sh
python remailer.py --bits 16
```

Terminal 2:

```sh
python client.py --from alice@example.org --to bob@example.com --subject Hi --body "Hello Bob"
```

The client prints the difficulty, nonce, solving time and acceptance status. Open the newly generated `.eml` file in `data/outbox/` with a text editor. The From header should be `anonymous@remailer.example`; the original sender address should not appear. The server listens on localhost (127.0.0.1), port 2525, by default. Both programs accept `--host` and `--port`. The default server difficulty is 20 bits; 16 is convenient for recording. Stop the server with Ctrl+C.

## Automated tests

```sh
python -m unittest -v
```

Five tests cover anonymous delivery, replay rejection, message and recipient tampering, expired proofs, and multiple-recipient/header-injection rejection. The tests use temporary directories and ephemeral local ports. The tampering test checks that altered inputs do not independently satisfy the puzzle before asserting rejection.

## Design
- `client.py`: retrieves difficulty, solves the puzzle and submits the request.
- `pow.py`: shared SHA-256 digest, leading-zero count and nonce search.
- `remailer.py`: validates requests, verifies proofs, rejects replays and generates new email files.
- `test_remailer.py`: automated tests.

The proof hashes a compact UTF-8 JSON array of recipient, subject, body, timestamp and nonce. For k leading zero bits, expected solving work is 2^k hashes; verification needs one hash plus validation and replay checks. Altering a hashed field generally invalidates the old proof; a modified input may independently satisfy the target with probability about 2^-k. Proofs expire after one hour, with up to 120 seconds of future clock skew. One recipient is allowed per proof.

The remailer generates fresh email headers and does not copy sender address or IP into delivered headers. `data/private.log` records the claimed sender, peer IP and recipient for the operator; `data/spent.txt` stores used digests across normal restarts.

## Limitations
- TCP traffic is plaintext; production transport would require TLS.
- The remailer operator can identify connections and see message contents; sender address ownership is not authenticated.
- Subjects and bodies can voluntarily reveal identity; timing analysis is not addressed.
- Proof-of-work raises the cost of bulk messaging, but does not eliminate spam or resource abuse.
- The spent-proof list grows indefinitely. A crash between writing a message and recording its digest can permit duplicate delivery.
- Client rejects difficulty above 28 bits; the server's difficulty should be configured to a reasonable positive value.

## Submission hygiene
Do not include generated `data/`, private logs, `__pycache__/`, or local test artifacts in the submitted source bundle. Keep all four Python filenames unchanged so imports and run commands work.
