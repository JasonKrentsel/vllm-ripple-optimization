"""Opt-in, pinned Ripple draft projection experiment; no GPU work on import."""


def register():
    """Execute outside vLLM's catch-and-ignore entry-point import block."""
    from .integration import register_impl

    register_impl()
