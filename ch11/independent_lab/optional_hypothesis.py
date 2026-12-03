"""Optional source: not executed in the reference environment; install trusted Hypothesis separately."""
from hypothesis import given, settings, strategies as st
from lab import Case, observed, oracle, properties, metamorphic

@settings(max_examples=200, deadline=None)
@given(st.lists(st.tuples(st.integers(1,100000),st.integers(1,3)),min_size=1,max_size=6),
       st.integers(1,500000),st.booleans())
def test_match(rows, paid, named):
    case=Case(tuple((f'INV-{100+j}',n,f'2027-01-{day:02}',None) for j,(n,day) in enumerate(rows)),
              paid,'INV-100' if named else 'ON ACCOUNT')
    result=observed(case)
    assert result == oracle(case)
    assert properties(case,result)
    assert metamorphic(case)
