"""Listing 18.2: is each version of the onboarding workflow a reducible graph?"""
import copy
from orch import check
from onboard import ONBOARD_V1

V0 = {"name": "chain-v0", "start": "create_feed", "end": "email", "nodes": {n: {} for n in
      ["create_feed", "csv_off", "backfill", "rematch", "email"]},
      "edges": [("create_feed", "csv_off", None), ("csv_off", "backfill", None), ("backfill", "rematch", None),
                ("rematch", "email", None)]}
DRAFT = copy.deepcopy(ONBOARD_V1); DRAFT["name"] = "onboard-draft (Rahul, 30 May)"
DRAFT["edges"].append(("detect_format", "reconcile", "known_format"))     # "skip the agent if we have seen the bank"
NOBOUND = copy.deepcopy(ONBOARD_V1); NOBOUND["name"] = "onboard-v1 without the loop bound"
del NOBOUND["nodes"]["build_importer"]["loop"]

for wf in (V0, DRAFT, NOBOUND, ONBOARD_V1):
    back, problems = check(wf)
    print(f"{wf['name']}: {len(wf['nodes'])} nodes, {len(wf['edges'])} edges, back edges {back or 'none'}")
    for p in problems or ["reducible: one entry per loop, every loop bounded, every bound has an exit hatch"]:
        print(f"    {p}")
