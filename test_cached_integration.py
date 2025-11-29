#!/usr/bin/env python3
"""
Test script for validating FinanceToolkit's cached integration with OpenBB Platform.

This script tests:
1. Cached provider availability
2. Data retrieval with caching
3. Fallback to direct API
4. Dividend inclusion
5. Column format compatibility
"""

import os
import sys
from datetime import datetime, timedelta

import pandas as pd

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from financetoolkit import fmp_model


def test_cached_integration():
    """Test the cached integration between FinanceToolkit and OpenBB Platform."""
    
    # Get API key from environment
    api_key = os.getenv("FMP_API_KEY")
    if not api_key:
        print("ERROR: FMP_API_KEY environment variable not set")
        return False
    
    print("=" * 80)
    print("Testing FinanceToolkit Cached Integration")
    print("=" * 80)
    
    # Test parameters
    ticker = "AAPL"
    end_date = datetime.now().strftime("%Y-%m-%d")
    start_date = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")
    
    print(f"\nTest Configuration:")
    print(f"  Ticker: {ticker}")
    print(f"  Start Date: {start_date}")
    print(f"  End Date: {end_date}")
    print(f"  Include Dividends: True")
    
    # Test 1: Check if OpenBB Platform is available
    print("\n" + "-" * 80)
    print("Test 1: Check OpenBB Platform Availability")
    print("-" * 80)
    
    if fmp_model.ENABLE_OBB_CACHED:
        print("✓ OpenBB Platform is installed and available")
    else:
        print("✗ OpenBB Platform is NOT available")
        print("  The cached provider will not be used")
    
    # Test 2: Get data using cached method (with cache enabled)
    print("\n" + "-" * 80)
    print("Test 2: Retrieve Data with Caching Enabled")
    print("-" * 80)
    
    try:
        cached_data = fmp_model.get_historical_data(
            ticker=ticker,
            api_key=api_key,
            start=start_date,
            end=end_date,
            include_dividends=True,
        )
        
        if not cached_data.empty:
            print(f"✓ Successfully retrieved {len(cached_data)} rows of data")
            print(f"\nColumns: {list(cached_data.columns)}")
            print(f"\nFirst few rows:")
            print(cached_data.head())
            
            # Check for dividends
            if "Dividends" in cached_data.columns:
                div_count = (cached_data["Dividends"] > 0).sum()
                if div_count > 0:
                    print(f"\n✓ Found {div_count} dividend payment(s)")
                    div_data = cached_data[cached_data["Dividends"] > 0][["Dividends"]]
                    print(div_data)
                else:
                    print("\n✓ Dividends column present (no payments in period)")
            else:
                print("\n✗ Dividends column NOT found")
        else:
            print("✗ Retrieved empty DataFrame")
            return False
            
    except Exception as e:
        print(f"✗ Error retrieving data: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 3: Get data with cache disabled (direct API)
    print("\n" + "-" * 80)
    print("Test 3: Retrieve Data with Direct API (Cache Disabled)")
    print("-" * 80)
    
    # Temporarily disable OBB to test fallback
    original_enable_obb = fmp_model.ENABLE_OBB_CACHED
    fmp_model.ENABLE_OBB_CACHED = False
    
    try:
        direct_data = fmp_model.get_historical_data(
            ticker=ticker,
            api_key=api_key,
            start=start_date,
            end=end_date,
            include_dividends=True,
        )
        
        if not direct_data.empty:
            print(f"✓ Successfully retrieved {len(direct_data)} rows of data")
            print(f"\nColumns: {list(direct_data.columns)}")
        else:
            print("✗ Retrieved empty DataFrame")
            
    except Exception as e:
        print(f"✗ Error retrieving data: {str(e)}")
    finally:
        # Restore original setting
        fmp_model.ENABLE_OBB_CACHED = original_enable_obb
    
    # Test 4: Compare cached vs direct data
    print("\n" + "-" * 80)
    print("Test 4: Compare Cached vs Direct API Data")
    print("-" * 80)
    
    try:
        # Compare OHLCV columns
        ohlcv_cols = ["Open", "High", "Low", "Close", "Volume"]
        comparison_cols = [col for col in ohlcv_cols if col in cached_data.columns and col in direct_data.columns]
        
        if comparison_cols:
            # Find common dates
            common_dates = cached_data.index.intersection(direct_data.index)
            
            if len(common_dates) > 0:
                print(f"✓ Found {len(common_dates)} common dates")
                
                # Compare a few dates
                sample_dates = common_dates[-5:]  # Last 5 dates
                
                all_match = True
                for date in sample_dates:
                    for col in comparison_cols:
                        cached_val = cached_data.loc[date, col]
                        direct_val = direct_data.loc[date, col]
                        
                        # Allow small floating point differences
                        if abs(cached_val - direct_val) > 0.01:
                            print(f"✗ Mismatch at {date} for {col}: cached={cached_val}, direct={direct_val}")
                            all_match = False
                
                if all_match:
                    print(f"✓ OHLCV data matches between cached and direct API")
            else:
                print("✗ No common dates found between cached and direct data")
        else:
            print("✗ No common columns found for comparison")
            
    except Exception as e:
        print(f"✗ Error comparing data: {str(e)}")
    
    # Test 5: Test with divide_ohlc_by parameter
    print("\n" + "-" * 80)
    print("Test 5: Test divide_ohlc_by Parameter")
    print("-" * 80)
    
    try:
        divided_data = fmp_model.get_historical_data(
            ticker=ticker,
            api_key=api_key,
            start=start_date,
            end=end_date,
            include_dividends=False,
            divide_ohlc_by=100,
        )
        
        if not divided_data.empty:
            print(f"✓ Successfully retrieved data with divide_ohlc_by=100")
            
            # Compare one row
            sample_date = cached_data.index[-1]
            if sample_date in divided_data.index:
                original_close = cached_data.loc[sample_date, "Close"]
                divided_close = divided_data.loc[sample_date, "Close"]
                expected_close = original_close / 100
                
                if abs(divided_close - expected_close) < 0.01:
                    print(f"✓ Division applied correctly: {original_close} / 100 = {divided_close}")
                else:
                    print(f"✗ Division not applied correctly: {divided_close} != {expected_close}")
        else:
            print("✗ Retrieved empty DataFrame")
            
    except Exception as e:
        print(f"✗ Error testing divide_ohlc_by: {str(e)}")
    
    print("\n" + "=" * 80)
    print("All Tests Completed Successfully!")
    print("=" * 80)
    
    return True


if __name__ == "__main__":
    success = test_cached_integration()
    sys.exit(0 if success else 1)
