from django.utils.functional import cached_property


class AgedDebtReport:
    def __init__(self, tenant):
        self.tenant = tenant

    @cached_property
    def buckets(self):
        return {"0-30": 0, "31-60": 0, "61-90": 0, "90+": 0}
