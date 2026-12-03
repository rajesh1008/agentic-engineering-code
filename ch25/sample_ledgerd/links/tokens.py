from django.utils import functional


class LinkBatch:
    @functional.cached_property
    def expiry(self):
        return 30
