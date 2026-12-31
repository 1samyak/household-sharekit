"""Exact, offline expense and manual reimbursement preview."""
import re

TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
MAX_AMOUNT = 10**15


def shape(value, keys):
    if type(value) is not dict or set(value) != set(keys.split()):
        raise ValueError("missing or unknown fields")


def token(value):
    if type(value) is not str or not TOKEN.fullmatch(value):
        raise ValueError("invalid opaque identifier")
    return value


def positive(value, limit=MAX_AMOUNT):
    if type(value) is not int or not 1 <= value <= limit:
        raise ValueError("invalid positive integer")
    return value


def allocate(amount_minor, weights):
    """Largest-remainder weighted allocation; ties by ascending opaque ID."""
    amount = positive(amount_minor)
    if type(weights) is not dict or not 1 <= len(weights) <= 100:
        raise ValueError("invalid weights")
    for key, weight in weights.items():
        token(key)
        positive(weight, 10**9)
    denominator = sum(weights.values())
    parts = {key: divmod(amount * weight, denominator)
             for key, weight in weights.items()}
    shares = {key: pair[0] for key, pair in parts.items()}
    rest = amount - sum(shares.values())
    order = sorted(parts, key=lambda key: (-parts[key][1], key))
    for key in order[:rest]:
        shares[key] += 1
    return dict(sorted(shares.items()))


def replay(snapshot):
    """Replay a caller-supplied ordered fictional expense history."""
    shape(snapshot, "currency members events")
    currency = snapshot["currency"]
    if type(currency) is not str or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("invalid currency")
    members = snapshot["members"]
    if type(members) is not list or not 2 <= len(members) <= 100:
        raise ValueError("invalid members")
    members = [token(x) for x in members]
    if len(set(members)) != len(members):
        raise ValueError("duplicate member")
    events = snapshot["events"]
    if type(events) is not list or len(events) > 10000:
        raise ValueError("invalid events")
    balances = dict.fromkeys(members, 0)
    ids = set()
    audit = []
    for event in events:
        if type(event) is not dict:
            raise ValueError("invalid event")
        kind = event.get("kind")
        if kind == "expense":
            shape(event, "id kind currency amount_minor payer weights")
        elif kind == "reimbursement":
            shape(event, "id kind currency amount_minor sender recipient")
        else:
            raise ValueError("unknown event kind")
        eid = token(event["id"])
        if eid in ids:
            raise ValueError("duplicate event")
        ids.add(eid)
        if event["currency"] != currency:
            raise ValueError("currency mismatch")
        amount = positive(event["amount_minor"])
        if kind == "expense":
            payer = token(event["payer"])
            shares = allocate(amount, event["weights"])
            if payer not in balances or not set(shares) <= set(balances):
                raise ValueError("unknown member")
            balances[payer] += amount
            for member, share in shares.items():
                balances[member] -= share
            row = {"id": eid, "kind": kind, "payer": payer,
                   "amount_minor": amount, "shares_minor": shares}
        else:
            sender, recipient = token(event["sender"]), token(event["recipient"])
            if sender not in balances or recipient not in balances or sender == recipient:
                raise ValueError("invalid reimbursement participants")
            if amount > -balances[sender] or amount > balances[recipient]:
                raise ValueError("reimbursement exceeds current net obligation or receivable")
            balances[sender] += amount
            balances[recipient] -= amount
            row = {"id": eid, "kind": kind, "sender": sender,
                   "recipient": recipient, "amount_minor": amount}
        assert sum(balances.values()) == 0
        audit.append(row)
    return {"currency": currency, "balances_minor": balances, "audit": audit,
            "payment_authorized": False}


def shareable(result):
    """Minimized positional balances, not an anonymity guarantee."""
    return {"currency": result["currency"],
            "balances_minor": [{"position": pos, "net_minor": net}
                               for pos, net in enumerate(result["balances_minor"].values(), 1)],
            "payment_authorized": False}
