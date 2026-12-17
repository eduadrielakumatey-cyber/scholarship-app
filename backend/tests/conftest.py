import pytest


@pytest.fixture(autouse=True)
def _fresh_fetch_cache():
    """polite_get caches pages for a run; tests swap in fake pages per test."""
    from scraper import link_checker

    link_checker._cache.clear()
    yield
    link_checker._cache.clear()
