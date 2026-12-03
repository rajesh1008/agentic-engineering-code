from django.utils.functional import cached_property as memo


class Journal:
    @memo
    def lines(self):
        return []
