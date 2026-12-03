"""Template validator: replace the checks with your workflow's rules. Exit 1 on any error."""
import json, sys
plan = json.load(open(sys.argv[1]))
errors = [f"item {i}: missing id" for i, item in enumerate(plan.get("items", [])) if "id" not in item]
print("\n".join(errors) or "OK")
sys.exit(1 if errors else 0)
