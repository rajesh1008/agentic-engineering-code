---
name: integration-skill
description: Uses the <system> MCP server to <action> and <action>, following <team>'s rate limits and naming rules. Use when the user asks to <task in that system> or mentions <system name>.
compatibility: Requires the <server-name> MCP server to be connected.
allowed-tools: Read
---

# Working with <system>

Call tools by their fully qualified names, for example `<server-name>:<tool_name>`.

## Order of operations
1. Look up before you write: call `<server-name>:<search_tool>` first.
2. Write with the smallest scope the task allows.
3. Report the identifier of anything you created.

## Limits
See [references/limits.md](references/limits.md) for quotas and the error codes worth retrying.
