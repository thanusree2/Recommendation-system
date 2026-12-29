"""Native C++ backend sources and build helper.

The build helper is imported explicitly (``recommendation_engine.cpp.build``)
rather than re-exported here, so ``python -m recommendation_engine.cpp.build``
runs without a runpy double-import warning.
"""
