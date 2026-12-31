# The transitional provisions (övergångsbestämmelser) printed after the last
# paragraph of a statute, returned verbatim under the act they belong to. They say
# which cases an act applies to and when, which can differ from the day it enters
# into force. The text is not interpreted.

from sfs_parser import patterns


def transitional_provisions(text: str) -> dict[str, str]:
    """Split a statute's transitional provisions by amending act.

    Args:
        text: The consolidated statute text.

    Returns:
        The provisions of each act, keyed by its SFS number, in document order.
        Empty when the statute has none.
    """
    lines = [line.rstrip() for line in text.splitlines()]
    begin = next((i for i, x in enumerate(lines) if patterns.TRANSITIONAL_HEADING.match(x)), None)
    if begin is None:
        return {}
    provisions: dict[str, list[str]] = {}
    act = None
    for line in lines[begin + 1 :]:
        if patterns.ANNEX_HEADING.match(line):
            break
        if patterns.TRANSITIONAL_ACT.match(line):
            act = provisions.setdefault(line.strip(), [])
        elif act is not None:
            act.append(line)
    return {number: "\n".join(body).strip() for number, body in provisions.items()}
