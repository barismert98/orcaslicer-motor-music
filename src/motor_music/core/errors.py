"""Errors shared by the planner and the safety gate."""


class SafetyError(ValueError):
    """The request or the output would break a machine limit. Output is refused, never clipped."""
