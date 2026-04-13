#!/usr/bin/env python3
"""Script to seed the database with initial data."""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db.seed import run_seed

if __name__ == "__main__":
    asyncio.run(run_seed())
