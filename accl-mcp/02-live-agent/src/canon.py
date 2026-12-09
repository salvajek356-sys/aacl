"""ACCL-MCP-01 shared primitives — the ONLY module shared between
proxy and verifier (ACCL independent-computation discipline).

Canonical form (ACCL Phase7.3, accl_final/canonical.py):
json.dumps(sort_keys=True, ensure_ascii=True, separators=(',',':'),
allow_nan=False) encoded as ASCII; SHA-256, lower-case hex.
Strict parsing: duplicate members and NaN/Infinity rejected.
"""
import hashlib
import json


class CanonError(ValueError):
    pass


def canonical_json(obj):
    try:
        return json.dumps(obj, sort_keys=True, ensure_ascii=True,
                          separators=(",", ":"), allow_nan=False).encode("ascii")
    except (ValueError, TypeError) as exc:
        raise CanonError(f"cannot canonicalise: {exc}") from exc


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def digest(obj):
    return sha256_bytes(canonical_json(obj))


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CanonError(f"duplicate JSON member: {key}")
        result[key] = value
    return result


def _reject_constant(value):
    raise CanonError(f"invalid JSON constant: {value}")


def strict_loads(text):
    """Parse JSON strictly: duplicate members, NaN/Infinity rejected."""
    try:
        return json.loads(text, object_pairs_hook=_unique_pairs,
                          parse_constant=_reject_constant)
    except CanonError:
        raise
    except (ValueError, TypeError) as exc:
        raise CanonError(f"cannot parse JSON: {exc}") from exc
