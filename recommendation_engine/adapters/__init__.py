"""Domain adapters: translate domain records into engine inputs.

The core engine never imports these; adding a new domain is a new adapter.
"""

from recommendation_engine.adapters.base import DomainAdapter
from recommendation_engine.adapters.ecommerce import EcommerceAdapter
from recommendation_engine.adapters.healthcare import HealthcareAdapter

__all__ = ["DomainAdapter", "HealthcareAdapter", "EcommerceAdapter"]
