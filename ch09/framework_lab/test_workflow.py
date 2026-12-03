import importlib.util
import unittest
from workflow import CASES, ENGINES, expected, run_case


def available(name):
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


class ContractTests(unittest.TestCase):
    pass


def make_test(engine, case):
    def test(self):
        self.assertEqual(run_case(ENGINES[engine], case), expected(case))
    return test


for engine, module in [('direct', None), ('langgraph', 'langgraph'), ('adk', 'google.adk')]:
    for case in CASES:
        method = make_test(engine, case)
        if module is not None and not available(module):
            method = unittest.skip(f'{module} absent; SDK integration not executed')(method)
        setattr(ContractTests, f'test_{engine}_{case.name}', method)
