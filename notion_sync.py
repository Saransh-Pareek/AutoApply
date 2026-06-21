#!/usr/bin/env python3
"""
notion_sync.py — Read/write the Notion job tracker
Database data_source_id: 6912ec0b-a15b-4fa8-9699-baf13eb53988
"""

import subprocess, json, sys
from datetime import date

# Notion MCP is available via Claude Code's MCP system
# We call it via the orchestrator's context — this module provides helpers
# that the orchestrator calls directly using the MCP tools.

DATASOURCE_ID = "6912ec0b-a15b-4fa8-9699-baf13eb53988"

def already_tracked(existing_companies: list[str], company: str, title: str) -> bool:
    """Check if this company+role is already in Notion."""
    key = f"{company.lower().strip()}|{title.lower().strip()}"
    return any(
        f"{e.lower().strip()}" in key or key in f"{e.lower().strip()}"
        for e in existing_companies
    )
