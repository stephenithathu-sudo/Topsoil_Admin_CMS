"""Supabase client dependencies for public and privileged database access."""

from functools import lru_cache

from supabase import Client, create_client

from .config import get_settings


@lru_cache
def get_public_db() -> Client:
    """Return a cached client using the Supabase anon key."""
    settings = get_settings()
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)


@lru_cache
def get_admin_db() -> Client:
    """Return a cached server-side client using the Supabase service-role key."""
    settings = get_settings()
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_KEY)
