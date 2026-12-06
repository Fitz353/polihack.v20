"""The service layer: REST endpoints, agent tools, A2A and MCP all call these functions (TEAM_PLAN 3.3 rule 1).

A service that acts on a capability calls policy.check(), then scopes to what the caller may see (own case,
own client: see policy.py).
"""
