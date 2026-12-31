# Household Sharekit

A dependency-free, local reference engine for shared household expense accounting. Split a fictional purchase into exact weighted minor-unit shares, replay manually recorded reimbursements, and export positional net balances. No bank connection, payment initiation, settlement advice or contact sharing.

## Quickstart

Python 3.11 or later.

```sh
python -m household_sharekit examples/fictional-group.json
python -m household_sharekit examples/fictional-group.json --shareable
python -m unittest discover -s tests -v
```

Install locally with `python -m pip install .` (requires setuptools 77+) and use the `household-sharekit` command with the same arguments.

The sample uses fictional INR minor units. A pays 1,001 across three equal weights, yielding shares A 334, B 334, C 333. B then pays 600 for A:C at weights 1:2 (200 and 400). Before reimbursement, net positions are A +467, B +266, C −733. Recording C's 300 reimbursement to A leaves A +167, B +266, C −433. Sum remains zero.

## Contract

Input JSON has exactly `currency`, `members`, and ordered `events`. The example shows the entire schema. Currency must be a three-letter uppercase token: not an ISO registry check. The caller determines its unit scale. Every event declares the same currency; no exchange rates or conversion. Member and event IDs are unique opaque ASCII alphanumeric tokens (hyphen and underscore allowed after first letter/digit). No real names, emails, addresses or free-text notes. 2–100 members; at most 10,000 events; 2 MB CLI input. Amounts are positive integers at most 10^15.

Each expense has one payer; weights name participants as a map of positive integers (up to 10^9 each). Payer need not participate in the split. Compute amount × weight / sum(weights); assign each quotient's floor, then distribute remaining minor units by descending fractional remainder with ascending opaque-ID tie-break. Shares always sum to the expense amount. Positive net balance is an amount to receive from the group, negative a net amount owed, not a particular bilateral debt. A manual reimbursement entry must have a debtor sender and creditor recipient with sufficient current net positions; it shifts both balances toward zero. Order is explicit; no timestamps inferred. Overpayments, reversed or disputed reimbursements are out of scope, not silently netted. Reimbursement entries describe caller-attested events, not money movement or confirmation.

Default replay emits balances and an audit of explicit expense allocations and recorded reimbursement amounts. With `--shareable`, event IDs, amounts, parties and member IDs are omitted, leaving currency and balances by original member-list position. This is data minimization, **not anonymity**: recipients may infer identities or events. Review before sharing. There is no auto-send or storage. Every output has `payment_authorized: false`. Duplicate IDs (including identical retries), duplicate JSON keys, invalid types, unknown fields, invalid participants, and mismatched currency fail closed with exit 2 and no partial output.

```python
from household_sharekit import allocate, replay
import json
assert allocate(1001, {"C": 1, "B": 1, "A": 1}) == {"A": 334, "B": 334, "C": 333}
with open("examples/fictional-group.json") as f:
    assert replay(json.load(f))["balances_minor"] == {"A": 167, "B": 266, "C": -433}
```

This v0.1 has no real funds, account linking, access authorization, individual debt matching, optimizer, tax/legal classification, payment rails, network, durable replay state, concurrent editing, FX or production claims. Reconstruct net balances only from a complete, caller-verified history. Repeated identified requests are rejected rather than deduplicated. Separate projects may choose another replay policy; do not infer one here.

MIT license.
