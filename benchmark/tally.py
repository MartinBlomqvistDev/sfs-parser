# A running count of passed and failed checks. The benchmark keeps one tally for
# checks against the ground truth and one for invariants, so the report can say
# which kind of evidence each number rests on.


class Tally:
    """Counts passed and failed checks and records what failed."""

    def __init__(self) -> None:
        """Start with no checks recorded."""
        self.passed = 0
        self.failed = 0
        self.failures: list[str] = []

    def check(self, condition: bool, label: str) -> bool:
        """Record one check.

        Args:
            condition: True when the check passes.
            label: What was checked, shown if it fails.

        Returns:
            The condition, so callers can branch on it.
        """
        if condition:
            self.passed += 1
        else:
            self.failed += 1
            self.failures.append(label)
        return condition

    @property
    def total(self) -> int:
        """Return the number of checks recorded."""
        return self.passed + self.failed
