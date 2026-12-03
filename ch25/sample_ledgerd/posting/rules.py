import functools


@functools.lru_cache(maxsize=None)
def account_for(code):
    return code.upper()
