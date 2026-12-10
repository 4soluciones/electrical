"""Settings used only to run the automated test suite locally.

The development settings point the cache to memcached, which is not required
for the tests. LocMemCache keeps the suite self-contained.
"""

from .settings import *  # noqa: F401,F403

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
    }
}

DATABASES['default'].setdefault('TEST', {})['SERIALIZE'] = False
