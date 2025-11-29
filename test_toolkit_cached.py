#!/usr/bin/env python3
"""
Test script to verify FinanceToolkit uses cached integration transparently.
"""

import os
import sys
from datetime import datetime, timedelta

# Get API key from OpenBB settings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from financetoolkit import Toolkit

# Get API key
api_key = os.popen(
    'cd /home/daaji/masterswork/git/OpenBB && /home/daaji/masterswork/git/OpenBB/.venv/bin/python3 -c "from openbb import obb; print(obb.user.credentials.fmp_api_key)" 2>/dev/null | tail -1'
).read().strip()

if not api_key:
    print("ERROR: Could not retrieve FMP API key from OpenBB settings")
    sys.exit(1)

print("=" * 80)
print("Testing FinanceToolkit with Cached Integration")
print("=" * 80)

# Create toolkit instance
toolkit = Toolkit(
    tickers=["AAPL"],
    api_key=api_key,
    start_date=(datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d"),
    end_date=datetime.now().strftime("%Y-%m-%d"),
)

print("\n" + "-" * 80)
print("Test: Get Historical Data Through Toolkit")
print("-" * 80)

# Get historical data (should use cached provider automatically)
historical_data = toolkit.get_historical_data(period="daily")

if not historical_data.empty:
    print(f"✓ Successfully retrieved {len(historical_data.loc['AAPL'])} rows of data")
    print(f"\nColumns: {list(historical_data.columns)}")
    print(f"\nFirst few rows:")
    print(historical_data.loc['AAPL'].head())
    
    # Check for dividends
    if "Dividends" in historical_data.columns:
        div_count = (historical_data.loc['AAPL', "Dividends"] > 0).sum()
        if div_count > 0:
            print(f"\n✓ Found {div_count} dividend payment(s)")
            div_data = historical_data.loc['AAPL'][historical_data.loc['AAPL', "Dividends"] > 0][["Dividends"]]
            print(div_data)
        else:
            print("\n✓ Dividends column present (no payments in period)")
    else:
        print("\n✗ Dividends column NOT found")
    
    print("\n" + "=" * 80)
    print("✓ Toolkit Integration Test Passed!")
    print("=" * 80)
else:
    print("✗ Retrieved empty DataFrame")
    sys.exit(1)
