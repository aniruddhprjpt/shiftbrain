import re

_UK_MOBILE = re.compile(r"^\+447\d{9}$")
_SEPARATORS = re.compile(r"[\s\-().]")


def normalise_uk_mobile(raw: str) -> str:
    """Return a UK mobile number in E.164 form (+447...), or raise ValueError.

    Accepts the ways people actually type them: 07700 900123, +44 7700 900123,
    +44 (0)7700 900123, 447700900123, 0044 7700 900123.
    """
    num = _SEPARATORS.sub("", raw or "")
    if num.startswith("00"):
        num = "+" + num[2:]
    if num.startswith("+44"):
        rest = num[3:]
    elif num.startswith("44") and len(num) == 12:
        rest = num[2:]
    elif num.startswith("0"):
        rest = num[1:]
    elif num.startswith("7") and len(num) == 10:
        rest = num
    else:
        raise ValueError("Enter a UK mobile number, e.g. 07700 900123.")
    if rest.startswith("0"):  # +44 (0)7...
        rest = rest[1:]
    num = "+44" + rest
    if not _UK_MOBILE.match(num):
        raise ValueError("Enter a UK mobile number, e.g. 07700 900123.")
    return num
