"""Month-end repair script, 2023. Runs by hand under an operator login."""
from django.db import connection

FIX = "UPDATE posting_adjustment SET account = '7820' WHERE account = '7802'"


def run():
    connection.cursor().execute(FIX)
