"""Execute the parent, two recorded humanize edits and the published change.

Python 3.11+. No project checkout or internet needed. Adjust a file size from
the command line with python filesize_lab.py 999900. No arbitrary source,
filenames, format strings, or model calls are accepted.
"""
from __future__ import annotations
import sys, json, hashlib, re
from types import ModuleType

# Original humanize source by Jason Moiron and contributors, MIT license.
# See humanize-LICENCE.txt. Two model edits are used only in memory.
# https://github.com/python-humanize/humanize/tree/7574e0cc377d80db0d2756fc2c5e0b8799a6f8b4
# https://github.com/python-humanize/humanize/tree/823ad6096e1e5ba82ea876ce761fc2efebd76157
# First response SHA-256: d66c77096887899a3c4c2baeacb49a0d2961a6d2238b804578fb02e4018eed9d
# Retry SHA-256: 7a48562724bd28d3c0f147ecc0714860419e78ccc289c30219bf430ae42af1d6
translation=r'''"""Activate, get and deactivate translations."""

from __future__ import annotations

import gettext as gettext_module
from threading import local

TYPE_CHECKING = False
if TYPE_CHECKING:
    import os
    import pathlib

__all__ = ["activate", "deactivate", "decimal_separator", "thousands_separator"]

_TRANSLATIONS: dict[str | None, gettext_module.NullTranslations] = {
    None: gettext_module.NullTranslations()
}
_CURRENT = local()


# Mapping of locale to thousands separator
_THOUSANDS_SEPARATOR: dict[str | None, str] = {
    "de_DE": ".",
    "fr_FR": " ",
    "it_IT": ".",
    "pt_BR": ".",
    "hu_HU": " ",
    "lv": " ",
}

# Mapping of locale to decimal separator
_DECIMAL_SEPARATOR: dict[str | None, str] = {
    "de_DE": ",",
    "fr_FR": ".",
    "it_IT": ",",
    "pt_BR": ",",
    "hu_HU": ",",
    "lv": ",",
}


def _get_default_locale_path() -> pathlib.Path | None:
    package = __spec__ and __spec__.parent
    if not package:
        return None

    import importlib.resources

    with importlib.resources.as_file(importlib.resources.files(package)) as pkg:
        return pkg / "locale"


def get_translation() -> gettext_module.NullTranslations:
    return _TRANSLATIONS.get(getattr(_CURRENT, "locale", None), _TRANSLATIONS[None])


def activate(
    locale: str | None, path: str | os.PathLike[str] | None = None
) -> gettext_module.NullTranslations:
    """Activate internationalisation.

    Set `locale` as current locale. Search for locale in directory `path`.

    Args:
        locale (str | None): Language name, e.g. `en_GB`. If `None`, defaults to no
            translation. Similar to calling ``deactivate()``.
        path (str | pathlib.Path): Path to search for locales.

    Returns:
        dict: Translations.

    Raises:
        FileNotFoundError: If humanize cannot find the locale folder.
    """
    if locale is None or locale.startswith("en"):
        _CURRENT.locale = None
        return _TRANSLATIONS[None]

    if path is None:
        path = _get_default_locale_path()

    if path is None:
        msg = (
            "Humanize cannot determinate the default location of the 'locale' folder. "
            "You need to pass the path explicitly."
        )
        raise FileNotFoundError(msg)
    if locale not in _TRANSLATIONS:
        translation = gettext_module.translation("humanize", path, [locale])
        _TRANSLATIONS[locale] = translation
    _CURRENT.locale = locale
    return _TRANSLATIONS[locale]


def deactivate() -> None:
    """Deactivate internationalisation."""
    _CURRENT.locale = None


def _gettext(message: str) -> str:
    """Get translation.

    Args:
        message (str): Text to translate.

    Returns:
        str: Translated text.
    """
    return get_translation().gettext(message)


def _pgettext(msgctxt: str, message: str) -> str:
    """Fetches a particular translation.

    It works with `msgctxt` .po modifiers and allows duplicate keys with different
    translations.

    Args:
        msgctxt (str): Context of the translation.
        message (str): Text to translate.

    Returns:
        str: Translated text.
    """
    return get_translation().pgettext(msgctxt, message)


def _ngettext(message: str, plural: str, num: int) -> str:
    """Plural version of _gettext.

    Args:
        message (str): Singular text to translate.
        plural (str): Plural text to translate.
        num (int): The number (e.g. item count) to determine translation for the
            respective grammatical number.

    Returns:
        str: Translated text.
    """
    return get_translation().ngettext(message, plural, num)


def _gettext_noop(message: str) -> str:
    """Mark a string as a translation string without translating it.

    Example usage:
    ```python
    CONSTANTS = [_gettext_noop('first'), _gettext_noop('second')]
    def num_name(n):
        return _gettext(CONSTANTS[n])
    ```

    Args:
        message (str): Text to translate in the future.

    Returns:
        str: Original text, unchanged.
    """
    return message


def _ngettext_noop(singular: str, plural: str) -> tuple[str, str]:
    """Mark two strings as pluralized translations without translating them.

    Example usage:
    ```python
    CONSTANTS = [ngettext_noop('first', 'firsts'), ngettext_noop('second', 'seconds')]
    def num_name(n):
        return _ngettext(*CONSTANTS[n])
    ```

    Args:
        singular (str): Singular text to translate in the future.
        plural (str): Plural text to translate in the future.

    Returns:
        tuple: Original text, unchanged.
    """
    return singular, plural


def thousands_separator() -> str:
    """Return the thousands separator for a locale, default to comma.

    Returns:
         str: Thousands separator.
    """
    return _THOUSANDS_SEPARATOR.get(getattr(_CURRENT, "locale", None), ",")


def decimal_separator() -> str:
    """Return the decimal separator for a locale, default to dot.

    Returns:
         str: Decimal separator.
    """
    return _DECIMAL_SEPARATOR.get(getattr(_CURRENT, "locale", None), ".")
'''
parent=r'''"""Bits and bytes related humanization."""

from __future__ import annotations

from math import log

from humanize.i18n import _gettext as _

suffixes = {
    "decimal": (
        "kB",
        "MB",
        "GB",
        "TB",
        "PB",
        "EB",
        "ZB",
        "YB",
        "RB",
        "QB",
    ),
    "binary": (
        "KiB",
        "MiB",
        "GiB",
        "TiB",
        "PiB",
        "EiB",
        "ZiB",
        "YiB",
        "RiB",
        "QiB",
    ),
    "gnu": "KMGTPEZYRQ",
}


def naturalsize(
    value: float | str,
    binary: bool = False,
    gnu: bool = False,
    format: str = "%.1f",
) -> str:
    """Format a number of bytes like a human-readable filesize (e.g. 10 kB).

    By default, decimal suffixes (kB, MB) are used.

    Non-GNU modes are compatible with jinja2's `filesizeformat` filter.

    Examples:
        ```pycon
        >>> naturalsize(3000000)
        '3.0 MB'
        >>> naturalsize(300, False, True)
        '300B'
        >>> naturalsize(3000, False, True)
        '2.9K'
        >>> naturalsize(3000, False, True, "%.3f")
        '2.930K'
        >>> naturalsize(3000, True)
        '2.9 KiB'
        >>> naturalsize(10**28)
        '10.0 RB'
        >>> naturalsize(10**34 * 3)
        '30000.0 QB'
        >>> naturalsize(-4096, True)
        '-4.0 KiB'

        ```

    Args:
        value (int, float, str): Integer to convert.
        binary (bool): If `True`, uses binary suffixes (KiB, MiB) with base
            2<sup>10</sup> instead of 10<sup>3</sup>.
        gnu (bool): If `True`, the binary argument is ignored and GNU-style
            (`ls -sh` style) prefixes are used (K, M) with the 2**10 definition.
        format (str): Custom formatter.

    Returns:
        str: Human readable representation of a filesize.
    """
    if gnu:
        suffix = suffixes["gnu"]
    elif binary:
        suffix = suffixes["binary"]
    else:
        suffix = suffixes["decimal"]

    base = 1024 if (gnu or binary) else 1000
    bytes_ = float(value)
    abs_bytes = abs(bytes_)

    if abs_bytes == 1 and not gnu:
        return _("%d Byte") % int(bytes_)

    if abs_bytes < base:
        return f"{int(bytes_)}B" if gnu else _("%d Bytes") % int(bytes_)

    exp = int(min(log(abs_bytes, base), len(suffix)))
    space = "" if gnu else " "
    ret: str = format % (bytes_ / (base**exp)) + space + _(suffix[exp - 1])
    return ret
'''
region=r'''    exp = int(min(log(abs_bytes, base), len(suffix)))
    space = "" if gnu else " "
    ret: str = format % (bytes_ / (base**exp)) + space + _(suffix[exp - 1])
    return ret
'''
first=r'''    exp = int(min(log(abs_bytes, base), len(suffix)))
    space = "" if gnu else " "

    # Calculate the value with current exponent
    val = bytes_ / (base**exp)

    # Check if rounding causes carry to next unit boundary
    # We need to check if the formatted string represents a value >= base
    # This happens when val is close enough to base that formatting rounds it up

    # Determine precision from format string
    # Simple heuristic: find decimal places in %.Nf pattern
    import re
    match = re.search(r'%\.(\d+)f', format)
    if match:
        precision = int(match.group(1))
    else:
        precision = 0

    # Check if rounding up would reach or exceed base
    # If val >= base - (0.5 * 10**-precision), it might round to base or higher
    threshold = base - (0.5 * (10 ** -precision))

    if abs(val) >= threshold and exp < len(suffix):
        exp += 1
        val = bytes_ / (base**exp)

    ret: str = format % val + space + _(suffix[exp - 1])
    return ret
'''
second=r'''    exp = int(min(log(abs_bytes, base), len(suffix)))
    space = "" if gnu else " "

    # Calculate the value for the current exponent
    val = bytes_ / (base**exp)

    # Check if rounding causes a carry to the next unit boundary
    # We format with the given precision and check if it equals base (or -base)
    formatted_val_str = format % val

    try:
        rounded_val = float(formatted_val_str)
    except ValueError:
        rounded_val = val

    if abs(rounded_val) >= base and exp < len(suffix):
        exp += 1
        val = bytes_ / (base**exp)

    ret: str = format % val + space + _(suffix[exp - 1])
    return ret
'''
reference=r'''"""Bits and bytes related humanization."""

from __future__ import annotations

from math import log

from humanize.i18n import _gettext as _

suffixes = {
    "decimal": (
        "kB",
        "MB",
        "GB",
        "TB",
        "PB",
        "EB",
        "ZB",
        "YB",
        "RB",
        "QB",
    ),
    "binary": (
        "KiB",
        "MiB",
        "GiB",
        "TiB",
        "PiB",
        "EiB",
        "ZiB",
        "YiB",
        "RiB",
        "QiB",
    ),
    "gnu": "KMGTPEZYRQ",
}


def naturalsize(
    value: float | str,
    binary: bool = False,
    gnu: bool = False,
    format: str = "%.1f",
) -> str:
    """Format a number of bytes like a human-readable filesize (e.g. 10 kB).

    By default, decimal suffixes (kB, MB) are used.

    Non-GNU modes are compatible with jinja2's `filesizeformat` filter.

    Examples:
        ```pycon
        >>> naturalsize(3000000)
        '3.0 MB'
        >>> naturalsize(300, False, True)
        '300B'
        >>> naturalsize(3000, False, True)
        '2.9K'
        >>> naturalsize(3000, False, True, "%.3f")
        '2.930K'
        >>> naturalsize(3000, True)
        '2.9 KiB'
        >>> naturalsize(10**28)
        '10.0 RB'
        >>> naturalsize(10**34 * 3)
        '30000.0 QB'
        >>> naturalsize(-4096, True)
        '-4.0 KiB'

        ```

    Args:
        value (int, float, str): Integer to convert.
        binary (bool): If `True`, uses binary suffixes (KiB, MiB) with base
            2<sup>10</sup> instead of 10<sup>3</sup>.
        gnu (bool): If `True`, the binary argument is ignored and GNU-style
            (`ls -sh` style) prefixes are used (K, M) with the 2**10 definition.
        format (str): Custom formatter.

    Returns:
        str: Human readable representation of a filesize.
    """
    if gnu:
        suffix = suffixes["gnu"]
    elif binary:
        suffix = suffixes["binary"]
    else:
        suffix = suffixes["decimal"]

    base = 1024 if (gnu or binary) else 1000
    bytes_ = float(value)
    abs_bytes = abs(bytes_)

    if abs_bytes == 1 and not gnu:
        return _("%d Byte") % int(bytes_)

    if abs_bytes < base:
        return f"{int(bytes_)}B" if gnu else _("%d Bytes") % int(bytes_)

    exp = int(min(log(abs_bytes, base), len(suffix)))
    # The suffix is chosen from the unrounded byte count, but `format` rounds the
    # mantissa afterward; rounding can push it up to `base` (e.g. 999999 is
    # 999.999 kB, which formats to "1000.0 kB"). When that happens and a larger
    # suffix is available, step up one suffix so the result reads "1.0 MB".
    if exp < len(suffix) and abs(float(format % (abs_bytes / (base**exp)))) >= base:
        exp += 1
    space = "" if gnu else " "
    ret: str = format % (bytes_ / (base**exp)) + space + _(suffix[exp - 1])
    return ret
'''
sha={'parent': '1895d6dad77e0e87089417d1a76a5d40abc0cb6bfc23be5d1ae46c865e50bd20', 'first': '5fc73c5fe2d4db1bb915fbe131f38f476bf454bd16c06d486934356e2424e63f', 'second': 'ec60b0f0e9292828fc68f405b98f8fd7f761d94eea717fd2f494db753a85a5e9', 'published': 'cb231d8ec30d11a5c30c39da8ee016b9028f07ed8babad3963a0d33b6b9f14af'}



def load():
    # Isolate imports, even if a humanize package was already present.
    pkg=ModuleType("humanize")
    pkg.__path__=[]
    lang=ModuleType("humanize.i18n")
    lang.__package__="humanize"
    lang.__file__="humanize/i18n.py"
    old={k:sys.modules.get(k)for k in ("humanize","humanize.i18n")}
    result={}
    try:
        sys.modules.update({"humanize":pkg,"humanize.i18n":lang})
        pkg.i18n=lang
        exec(compile(translation,lang.__file__,"exec"),lang.__dict__)
        for name,code in sources.items():
            assert hashlib.sha256(code.encode()).hexdigest()==sha[name]
            instance=ModuleType("humanize.filesize")
            instance.__file__="humanize/filesize.py"
            instance.__package__="humanize"
            exec(compile(code,instance.__file__,"exec"),instance.__dict__)
            result[name]=instance.naturalsize
    finally:
        for name,value in old.items():
            if value is None:sys.modules.pop(name,None)
            else:sys.modules[name]=value
    return result


assert parent.count(region)==1
sources={"parent":parent,"first":parent.replace(region,first,1),
         "second":parent.replace(region,second,1),"published":reference}
functions=load()


def pair(raw,d=1,mode="decimal"):
    if type(raw)is not str or not re.fullmatch(r'[+-]?[0-9]{1,30}',raw):
        raise ValueError('Use a signed integer with at most 30 digits.')
    if type(d)is not int or d not in (0,1,2,3)or mode not in ('decimal','binary','gnu'):
        raise ValueError('Invalid options')
    x=int(raw)
    one='%.'+str(d)+'f'
    two='%1.'+str(d)+'f'
    values={k:[fn(x,binary=mode=='binary',gnu=mode=='gnu',format=fmt)for fmt in (one,two)]
            for k,fn in functions.items()}
    return dict(x=str(x),formats=[one,two],places=d,mode=mode,values=values,
                changed={k:v[0]!=v[1]for k,v in values.items()})


def grid():
    samples=range(999000,1000000)
    data=[pair(str(n))for n in samples]
    report={}
    for k in functions:
        misses=[int(t["x"])for t in data if t["changed"][k]]
        report[k]=dict(unequal=len(misses),minimum=min(misses)if misses else None,
            maximum=max(misses)if misses else None,
            differs_plain=sum(t['values'][k][0]!=t['values']['published'][0]for t in data),
            differs_width=sum(t['values'][k][1]!=t['values']['published'][1]for t in data))
    return dict(inputs=len(samples),start=min(samples),end=max(samples),rows=report)


def browser_check(raw,d,mode):return json.dumps(pair(raw,d,mode))


if __name__=='__main__':
    print(json.dumps(pair(sys.argv[1]if len(sys.argv)>1 else '999900'),indent=2))
    print(json.dumps(grid(),indent=2))

