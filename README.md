# HandoffGuard

Can a downstream task rely on the interface promised by a specific upstream revision? This reusable GenLayer registry matches every requirement against the **declared** guarantees of a wallet-scoped release. A writer changing UTF-8 to another encoding can break a reader even if both components pass their own tests.

## Verified Studionet instance

[Contract](https://explorer-studio.genlayer.com/address/0x65E5E48a32924647EEA0581110Cf70f90113d5C6).
The [manifest](demo.json) links five FINALIZED successful transactions in order:
deploy, publish, assess, accept, revoke. Two operator-owned test accounts were used.
The live comparison returned covered/0 and covered/1; acceptance was read back as
usable=true before revocation. Final state is revoked with usable=false; the
immutable acceptance remains readable. No token transfers or organic usage claimed.

Run `npm ci --ignore-scripts` and `node scripts/verify.mjs` on Node 22 to check source,
exact calls, senders, zero user value, fixtures, commitments and retained receipt.
Historical usable=true was observed before revoking; the verifier checks current
false and the finalized acceptance and revocation, not an archived historical call.

The earlier instance 0x842fDaf5A758c5093097E47C8Db94F0fdf9e19c3 is a failed
integration attempt, not this submitted deployment. Its array-format model output
was inconclusive. The submitted source requires an explicit object envelope.

## Reproduce in GenLayer Studio

Deploy [handoff_guard.py](contracts/handoff_guard.py) without arguments using normal consensus. Use two distinct test wallets. No payable calls or token transfers. Keep all records public and non-sensitive.

1. As producer P call publish with component `text-export`, previous `-`, SHA-256 of [producer.txt](examples/producer.txt) `898dd25cf2137bd38fc13dfa7824b96aa5cc553151ca8b886ba3e60d54cb78e0` and guarantees `["Records are always emitted as UTF-8 text.","Every record ends with a single LF byte."]`. Use current(P, "text-export") for the release ID. Read release and verify publisher, build, parent and manifest.
2. As consumer C call assess with that release ID, SHA-256 of [consumer.txt](examples/consumer.txt) `70ed75be2479e1a7a1210a98fa9fa4e1ce3bd062b064d1c3699c91bc3f9e50eb`, requirements `["Input records must be UTF-8 encoded.","Each record must end in one LF byte."]` and nonce `reader-001`. Use a fresh nonce per consumer. Find the assessment via events(0) or calculate its ID as SHA-256 of compact JSON ["review.v1",lowercaseConsumerAddress,nonce].
3. Read review(id). Expect covered with witness indices 0 and 1 in order. Only if eligible, call accept(id, consumer_hash) from C within 86400 seconds. Check receipt(id) and usable(id). A repeat call fails.
4. From P call revoke(release_id) or publish a successor using that release ID as previous. The previous receipt stays readable but usable becomes false. The next publish must name the last head even if revoked. A new assessment is required for each successor.

## Consensus and limitations

Network time, publisher, consumer, artifact hashes, parent, nonce, expiry, guarantees and requirements are bound to a SHA-256 commitment over compact sorted ASCII-escaped JSON. Validators rerun the comparison and require exact canonical equality including the full ordered witness vector, error category and commitment. Only a named consumer may consume an eligible assessment. Missing clauses, malformed responses or invalid indices cannot authorize. A conflict blocks; any unresolved clause otherwise makes the review inconclusive. Consensus can fail rather than record an assessment. Historical entries are immutable, while status and usability are current views. Events paginate newest first in pages of 20; offset is a count, not a page number.

The 24-hour window limits acceptance, not the subsequent lifetime of a receipt. Consult usable before relying on an acceptance and check expected identities and builds. One use applies per assessment, not per artifact. Wallets are not proof of independent people. The examples are plain fixture files, not binaries. The contract neither downloads nor verifies implementations, proves program correctness, authenticates external publishers, nor controls an external build pipeline. The model can misinterpret or be influenced by untrusted text. Independent integration tests remain necessary.

## Tests

Use Python 3.12 on Linux. Run `pip install -r requirements-test.txt`, `GENVM_VERSION=v0.6.0-rc19 pytest tests -q`, and `genvm-lint lint contracts/handoff_guard.py`. Tests execute the actual contract in GenLayer Direct Mode with mocked prompt responses, including explicit validator replay. See [CI](../../actions).
