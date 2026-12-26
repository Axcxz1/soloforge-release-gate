"""One chat, two proposed functions. Offline, standard-library Python 3.11+.

These are two historical editor outputs, not a new inference. Run this file
to check the two implementations against the behavior described in the issue.
On CPython 3.13+ the script also runs the standard-library reference.
The host's injected public example, stub files and the surrounding package
are intentionally absent in this small runtime test. See port.zip for those.
"""
import hashlib
import itertools
import json
import sys

# The two Python fences from review 487000. See the accompanying MIT notice.
FIRST_HASH = 'd6d7eedcc9cca40285dda6e62f362f678febdfa395bc73a5c9e774449d04789d'
FIRST = r'''def _batched(iterable, n):
    if n < 1:
        raise ValueError('n must be at least one')
    it = iter(iterable)
    while True:
        batch = tuple(islice(it, n))
        if not batch:
            break
        yield batch


try:
    from itertools import batched as _itertools_batched

    def batched(iterable, n, *, strict=False):
        if n < 1:
            raise ValueError('n must be at least one')
        it = iter(_itertools_batched(iterable, n))
        while True:
            try:
                batch = next(it)
            except StopIteration:
                break
            if strict and len(batch) != n:
                raise ValueError('batched(): incomplete final batch')
            yield tuple(batch)

except ImportError:

    def batched(iterable, n, *, strict=False):
        if n < 1:
            raise ValueError('n must be at least one')
        it = iter(iterable)
        while True:
            batch = tuple(islice(it, n))
            if not batch:
                break
            if strict and len(batch) != n:
                raise ValueError('batched(): incomplete final batch')
            yield batch

    batched.__doc__ = _batched.__doc__
'''

RETRY_HASH = '66541e30ac9ce0b4dc05b59457b4dc0470e3a2bf349ac345aa16ffc10cac5239'
RETRY = r'''def _batched(iterable, n):
    """Batch data into tuples of length *n*. The last batch may be shorter.

    >>> list(batched('ABCDEFG', 3))
    [('A', 'B', 'C'), ('D', 'E', 'F'), ('G',)]

    On Python 3.12 and above, this is an alias for :func:`itertools.batched`.
    """
    if n < 1:
        raise ValueError('n must be at least one')
    it = iter(iterable)
    while True:
        batch = tuple(islice(it, n))
        if not batch:
            break
        yield batch


try:
    from itertools import batched as _itertools_batched
except ImportError:
    def batched(iterable, n, *, strict=False):
        if strict:
            it = iter(iterable)
            while True:
                batch = tuple(islice(it, n))
                if not batch:
                    break
                if len(batch) < n:
                    raise ValueError('batched() incomplete final batch')
                yield batch
        else:
            yield from _batched(iterable, n)
else:
    def batched(iterable, n, *, strict=False):
        if strict:
            it = iter(iterable)
            while True:
                batch = tuple(islice(it, n))
                if not batch:
                    break
                if len(batch) < n:
                    raise ValueError('batched() incomplete final batch')
                yield batch
        else:
            yield from _itertools_batched(iterable, n)

    batched.__doc__ = _batched.__doc__
'''


SIZES = (-1, 0, 1, 2, 3, 7)
LENGTHS = (0, 1, 2, 3, 4, 5, 6, 9, 17)
FLAGS = ("omitted", False, True)


def _frozen_function(code, expected):
    if hashlib.sha256(code.encode("utf-8")).hexdigest() != expected:
        raise ValueError("The saved Python fragment changed")
    ns = {"islice": itertools.islice, "__name__": "reviewed_snapshot"}
    exec(compile(code, "reviewed_batch_function.py", "exec"), ns)
    return ns["batched"]


first = _frozen_function(FIRST, FIRST_HASH)
retry = _frozen_function(RETRY, RETRY_HASH)
standard = itertools.batched if sys.version_info >= (3, 13) else None


def _observe(fn, data, size, strict):
    values = []
    options = {} if strict == "omitted" else {"strict": strict}
    try:
        for part in fn(iter(data), size, **options):
            if not isinstance(part, tuple):
                raise RuntimeError("Changed result type")
            values.append(part)
    except (ValueError, TypeError) as exc:
        return type(exc).__name__, values
    return "ok", values


def _expected(data, size, strict):
    if size < 1:
        return "ValueError", []
    result = []
    for i in range(0, len(data), size):
        chunk = tuple(data[i:i+size])
        if strict is True and len(chunk) < size:
            return "ValueError", result
        result.append(chunk)
    return "ok", result


def run_one(size, length, strict):
    if type(size) is not int or size not in SIZES or type(length) is not int or length not in LENGTHS:
        raise ValueError("Choose an input in the saved test grid.")
    if not (type(strict) is bool or strict == "omitted"):
        raise ValueError("Choose the strict flag.")
    data = ("x" if length == 1 else "abcdefghijklmnopq"[:length])
    oracle = _expected(data, size, strict)
    result = {"python": sys.version.split()[0], "input": data}
    choices = [("first", first), ("retry", retry), ("reference", standard)]
    for name, fn in choices:
        event, parts = _observe(fn, data, size, strict) if fn else oracle
        if name == "reference" and (event, parts) != oracle:
            raise ValueError("Reference and written expectation disagree")
        result[name] = {"outcome": repr(parts) if event == "ok" else event,
                        "partial": repr(parts), "correct": (event, parts) == oracle}
    result["reference_kind"] = "itertools.batched" if standard else "written contract"
    return result


def run_all():
    changes = []
    for n, length, flag in itertools.product(SIZES, LENGTHS, FLAGS):
        data = list(range(length))
        target = _expected(data, n, flag)
        if standard and _observe(standard, data, n, flag) != target:
            raise ValueError("stdlib differs from the grid")
        for name, fn in (("first", first), ("retry", retry)):
            if _observe(fn, data, n, flag) != target:
                changes.append([name, n, length, flag])
    return {"total": len(SIZES) * len(LENGTHS) * len(FLAGS), "mismatches": changes}


def browser_check(size, length, flag):
    value = {0: False, 1: True, 2: "omitted"}[flag]
    return json.dumps(run_one(size, length, value))


if __name__ == "__main__":
    print(json.dumps(run_one(0, 1, True), indent=2))
    print(json.dumps(run_all(), indent=2))

