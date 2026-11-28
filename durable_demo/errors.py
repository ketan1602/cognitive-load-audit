"""The demo's own failures. Their messages never carry an address, a key or task content."""


class DemoError(Exception):
    """A precondition of the demo does not hold (stated in the message, without secrets)."""
