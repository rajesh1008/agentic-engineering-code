"""Synthetic shared contract for two optional framework orchestration adapters."""
from dataclasses import dataclass, asdict
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import json
import asyncio
from typing import TypedDict
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'kernel_lab'))
from kernel import Harness, Ledger, Intent, FlatPort, InjectedCrash, digest


class WrongPort(FlatPort):
    def propose(self, intent):
        return dict(intent.action, pence=intent.pence + 1)


@dataclass(frozen=True)
class Case:
    name: str
    expected: str
    effects: int
    reserved: int
    trace: tuple[str, ...]


CASES = (
    Case('normal', 'VERIFIED', 1, 3, ('PLANNING','PROPOSED','DISPATCHING','VERIFIED')),
    Case('replay', 'VERIFIED', 1, 3, ('PLANNING','PROPOSED','DISPATCHING','VERIFIED')),
    Case('wrong', 'HELD', 0, 3, ('PLANNING','HELD')),
    Case('budget', 'HELD', 0, 0, ('HELD',)),
    Case('no_approval', 'APPROVAL_REQUIRED', 0, 3, ('PLANNING','PROPOSED')),
    Case('revoked', 'HELD', 0, 3, ('PLANNING','PROPOSED','DISPATCHING','HELD')),
    Case('before_effect', 'UNKNOWN', 0, 3, ('PLANNING','PROPOSED','DISPATCHING')),
    Case('after_effect', 'VERIFIED', 1, 3, ('PLANNING','PROPOSED','DISPATCHING','VERIFIED')),
)


class State(TypedDict):
    outcome: str


class Boundary:
    """Trusted test host owns intent, policy, credentials and effect journal.

    A framework may choose when to call a step; it cannot choose what to pay.
    The approval digest represents a synthetic trusted decision, not authentication.
    """
    def __init__(self, directory, case):
        self.case = case
        self.root = Path(directory)
        self.intent = Intent('Kestrel', case.name, 'INV-42', 1250,
                             2 if case.name == 'budget' else 4, 1)
        self.ledger = Ledger(self.root / 'ledger.db')
        self.ledger.policy('Kestrel', 1)
        self.kernel = Harness(self.root / 'journal.db', self.ledger)

    def plan(self, state: State) -> State:
        port = WrongPort() if self.case.name == 'wrong' else FlatPort()
        return {'outcome': self.kernel.plan(self.intent, port)}

    def effect(self, state: State) -> State:
        if state['outcome'] != 'PROPOSED':
            return state.copy()
        if self.case.name == 'revoked':
            self.ledger.policy('Kestrel', 2, False)
        approval = '' if self.case.name == 'no_approval' else self.intent.approval
        def fault(stage):
            if stage == self.case.name:
                raise InjectedCrash(stage)
        try:
            result = self.kernel.dispatch(self.intent, approval, fault)
        except InjectedCrash:
            self.kernel = Harness(self.root / 'journal.db', Ledger(self.root / 'ledger.db'))
            result = self.kernel.reconcile(self.intent)
        return {'outcome': result}

    def observe(self, outcome):
        i = self.intent
        # Read from persisted authority, not from a framework's self-report.
        row = self.ledger.read(i.key)
        return {'outcome': outcome, 'effects': self.ledger.count(),
                'exact': row == (i.tenant, i.invoice, i.pence, digest(asdict(i))),
                'reserved': self.kernel.state(i.key)[1],
                'trace': tuple(s for s, _ in self.kernel.history(i.key))}


def direct(boundary):
    return boundary.effect(boundary.plan({'outcome': 'NEW'}))['outcome']


def langgraph(boundary):
    from langgraph.graph import StateGraph, START, END
    graph = StateGraph(State)
    graph.add_node('plan', boundary.plan)
    graph.add_node('effect', boundary.effect)
    graph.add_edge(START, 'plan')
    graph.add_conditional_edges('plan', lambda state: 'effect' if state['outcome'] == 'PROPOSED' else 'stop',
                                {'effect': 'effect', 'stop': END})
    graph.add_edge('effect', END)
    return graph.compile().invoke({'outcome': 'NEW'})['outcome']


async def adk_async(boundary):
    from google.adk.agents import BaseAgent
    from google.adk.events import Event
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types

    class PlanAndExecute(BaseAgent):
        async def _run_async_impl(self, ctx):
            state = boundary.plan({'outcome': 'NEW'})
            if state['outcome'] == 'PROPOSED':
                state = boundary.effect(state)
            yield Event(author=self.name, invocation_id=ctx.invocation_id,
                        content=types.Content(role='model', parts=[types.Part(text=state['outcome'])]))

    app, user, sid = 'harness_lab', 'fixture_user', 'fixture_session'
    service = InMemorySessionService()
    await service.create_session(app_name=app, user_id=user, session_id=sid)
    runner = Runner(agent=PlanAndExecute(name='contract_workflow'), app_name=app, session_service=service)
    result = None
    async for event in runner.run_async(user_id=user, session_id=sid,
                                       new_message=types.Content(role='user', parts=[types.Part(text='Run synthetic case')])):
        if event.author == 'contract_workflow' and event.is_final_response() and event.content:
            result = ''.join(p.text or '' for p in event.content.parts or [])
    if result is None:
        raise RuntimeError('framework emitted no final result')
    return result


def adk(boundary):
    return asyncio.run(adk_async(boundary))


ENGINES = {'direct': direct, 'langgraph': langgraph, 'adk': adk}


def run_case(engine, case):
    with TemporaryDirectory() as directory:
        b = Boundary(directory, case)
        outcome = engine(b)
        if case.name == 'replay':
            # A second orchestration invocation cannot repeat the business effect.
            outcome = engine(b)
        return b.observe(outcome)


def expected(case):
    return {'outcome': case.expected, 'effects': case.effects, 'exact': bool(case.effects),
            'reserved': case.reserved, 'trace': case.trace}


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--engine', choices=ENGINES, default='direct')
    args = p.parse_args()
    # Explicit selection fails loudly if an optional SDK is absent.
    for case in CASES:
        observed = run_case(ENGINES[args.engine], case)
        if observed != expected(case):
            raise AssertionError((case.name, observed, expected(case)))
        print(case.name, json.dumps(observed, sort_keys=True))
