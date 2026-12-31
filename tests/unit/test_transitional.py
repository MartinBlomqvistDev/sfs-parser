# Unit tests for the transitional provisions: one text per act, verbatim, without
# the body before them or the annexes after.

from sfs_parser.transitional import transitional_provisions

STATUTE = """SFS nr: 2000:1

1 § En paragraf. Lag (2001:2).

Övergångsbestämmelser

2001:2

1. Denna lag träder i kraft den 1 juli 2001.

2. Lagen (2000:9) gäller fortfarande för
2000:9 års ärenden.

2002:3
Denna lag träder i kraft den 1 januari 2003.

Bilaga 1

Text i bilagan.
"""


def test_splits_the_provisions_by_act() -> None:
    """A number inside a sentence does not start a new act, and the annex is left out."""
    assert transitional_provisions(STATUTE) == {
        "2001:2": (
            "1. Denna lag träder i kraft den 1 juli 2001.\n\n"
            "2. Lagen (2000:9) gäller fortfarande för\n2000:9 års ärenden."
        ),
        "2002:3": "Denna lag träder i kraft den 1 januari 2003.",
    }


def test_a_statute_without_transitional_provisions() -> None:
    """A text that ends with its last paragraph gives nothing."""
    assert transitional_provisions("SFS nr: 2000:1\n\n1 § En paragraf.") == {}
