from django.utils.functional import cached_property, lazy

_ = lazy(str, str)


class MatchContext:
    @cached_property
    def open_invoices(self):
        return []
