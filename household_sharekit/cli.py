"""Read bounded local JSON, emit only after successful replay."""
import argparse
import json
import sys
from .core import replay, shareable


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate JSON key")
        result[k] = v
    return result


def reject_constant(value):
    raise ValueError("invalid JSON constant")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    parser.add_argument("--shareable", action="store_true")
    args = parser.parse_args(argv)
    try:
        with open(args.input, "rb") as f:
            raw = f.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("input exceeds limit")
        result = replay(json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                                   parse_constant=reject_constant))
        if args.shareable:
            result = shareable(result)
        print(json.dumps(result, indent=2))
    except (OSError, UnicodeError, ValueError, RecursionError):
        print("invalid group history", file=sys.stderr)
        return 2
    return 0
