class EngineError(Exception):
    """Base class for actionable application failures."""


class ProviderUnavailable(EngineError):
    """A configured provider could not be contacted."""
