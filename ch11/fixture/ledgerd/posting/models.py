"""Toy stand-in for ledgerd's posting models (Django-style). Not a real ORM: enough shape for the lint lab."""
from decimal import Decimal


class _Manager:
    def __init__(self):
        self.rows = []

    def create(self, **kw):
        self.rows.append(kw)
        return kw

    def bulk_create(self, objs):
        self.rows.extend(objs)
        return objs


class Adjustment:
    objects = _Manager()

    def __init__(self, **kw):
        self.__dict__.update(kw)

    def save(self):
        Adjustment.objects.rows.append(self.__dict__)


class PeriodLock:
    locked_until = "2027-02-28"
