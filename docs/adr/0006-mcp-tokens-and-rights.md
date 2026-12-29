# 0006 MCP identity comes from the token

Context: tool arguments can be chosen by a model or by a document that tries to steer it.

Decision: a bearer token maps to a fixed list of spaces in server configuration; no tool takes an
identity or a space. The agent calls equipment tools only for users who can read Maintenance.

Consequence: a prompt cannot widen access. Static tokens suit a demo; production needs an
authorization server.
