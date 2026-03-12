from __future__ import annotations

from src.services.domain_registry import DomainRegistry


def register_domain_adapters(registry: DomainRegistry) -> None:
    """
    Register project-specific domain adapters here.

    Example:
        from src.models.domain_template import ExampleDomainAdapter
        registry.register(ExampleDomainAdapter())
    """

    # Intentionally empty for template projects.
    return
