# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
import re

_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
# Civil identification number (8 digits and its check digit), two version
# characters and the check digit of the whole document number.
_CITIZEN_CARD_RE = re.compile(r"^\d{9}[A-Z0-9]{2}\d$")


def compact_citizen_card(number):
    """Document number without spaces, dots or dashes, in upper case."""
    return re.sub(r"[\s.\-]", "", number or "").upper()


def is_valid_citizen_card(number):
    """Check the document number of a Portuguese citizen card.

    Letters count as 10 to 35 and, from the right, every second value is
    doubled (minus 9 when it goes over 9): the total must be a multiple of 10.
    """
    number = compact_citizen_card(number)
    if not _CITIZEN_CARD_RE.match(number):
        return False
    total = 0
    for position, char in enumerate(reversed(number)):
        value = _ALPHABET.index(char)
        if position % 2:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0
