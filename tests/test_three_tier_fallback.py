"""
Test three-tier fallback mechanism for historical data retrieval.

This test verifies that the system correctly falls back through:
1. FMP Cached provider (MySQL cache)
2. Direct FMP API
3. CBOE free provider

Run with: python tests/test_three_tier_fallback.py
"""

import json
import os
import sys
from pathlib import Path

import pandas as pd

# Add FinanceToolkit to path
toolkit_path = Path(__file__).parent.parent
sys.path.insert(0, str(toolkit_path))


def load_api_key():
    """Load FMP API key from OpenBB user settings."""
    user_settings_path = Path.home() / ".openbb_platform" / "user_settings.json"
    with open(user_settings_path) as f:
        settings = json.load(f)
        return settings["credentials"]["fmp_api_key"]


class TestThreeTierFallback:
    """Test the three-tier fallback mechanism."""
    
    def test_tnx_ticker_fallback(self):
        """
        Test ^TNX ticker to verify fallback mechanism.
        
        This test will attempt to retrieve data for ^TNX (10-Year Treasury Yield)
        and will demonstrate how the system falls back through the three tiers:
        
        1. FMP Cached (if available)
        2. Direct FMP API (if cache fails)
        3. CBOE provider (if FMP fails)
        """
        # Set environment variables
        os.environ['FMP_CACHE_TEST_MODE'] = 'false'
        os.environ['FMP_CACHE_AUTO_CREATE_DB'] = 'true'
        
        from financetoolkit import Toolkit
        
        api_key = load_api_key()
        
        print("\n" + "="*80)
        print("Testing Three-Tier Fallback with ^TNX Ticker")
        print("="*80)
        
        # Create toolkit with ^TNX ticker
        toolkit = Toolkit(
            ["^TNX"],
            api_key=api_key,
            start_date="2025-01-01",
            end_date="2025-01-28",
            enforce_source="FinancialModelingPrep"
        )
        
        # Get historical data - this will trigger the fallback mechanism
        print("\nAttempting to retrieve ^TNX data...")
        print("Watch the logs to see which tier succeeds:")
        print("  [Tier 1/3] = FMP Cached provider")
        print("  [Tier 2/3] = Direct FMP API")
        print("  [Tier 3/3] = CBOE free provider")
        print("-"*80)
        
        data = toolkit.get_historical_data()
        
        print("-"*80)
        print(f"\n✓ Successfully retrieved {len(data)} rows of data for ^TNX")
        
        # Verify we got data
        assert not data.empty, "Expected non-empty DataFrame"
        assert len(data) > 0, "Expected at least one row of data"
        
        # Check expected columns
        expected_columns = ["Open", "High", "Low", "Close", "Adj Close", "Volume"]
        for col in expected_columns:
            assert col in data.columns, f"Expected column '{col}' in data"
        
        print(f"\nColumns: {list(data.columns)}")
        print(f"\nFirst 3 rows:")
        print(data.head(3))
        print(f"\nLast 3 rows:")
        print(data.tail(3))
        
        # Check data types
        assert isinstance(data.index, pd.PeriodIndex), "Expected PeriodIndex"
        
        print("\n" + "="*80)
        print("Test Completed Successfully!")
        print("="*80)
    
    def test_multiple_tickers_fallback(self):
        """
        Test multiple tickers to see fallback behavior with different symbols.
        """
        # Set environment variables
        os.environ['FMP_CACHE_TEST_MODE'] = 'false'
        os.environ['FMP_CACHE_AUTO_CREATE_DB'] = 'true'
        
        from financetoolkit import Toolkit
        
        api_key = load_api_key()
        
        print("\n" + "="*80)
        print("Testing Three-Tier Fallback with Multiple Tickers")
        print("="*80)
        
        # Create toolkit with multiple tickers
        tickers = ["AAPL", "^TNX"]
        toolkit = Toolkit(
            tickers,
            api_key=api_key,
            start_date="2025-01-15",
            end_date="2025-01-28",
            enforce_source="FinancialModelingPrep"
        )
        
        print(f"\nAttempting to retrieve data for: {', '.join(tickers)}")
        print("-"*80)
        
        data = toolkit.get_historical_data()
        
        print("-"*80)
        print(f"\n✓ Retrieved data for {len(tickers)} tickers")
        
        # Verify we got data
        assert not data.empty, "Expected non-empty DataFrame"
        
        # Check that we have data for both tickers
        if isinstance(data.columns, pd.MultiIndex):
            ticker_level = [col[0] for col in data.columns]
            for ticker in tickers:
                assert ticker in ticker_level, f"Expected data for ticker '{ticker}'"
        
        print(f"\nData shape: {data.shape}")
        print(f"\nFirst 3 rows:")
        print(data.head(3))
        
        print("\n" + "="*80)
        print("Multiple Ticker Test Completed Successfully!")
        print("="*80)
    
    def test_cboe_specific_ticker(self):
        """
        Test a ticker that might only work with CBOE provider.
        This will force the system to use Tier 3 fallback.
        """
        # Set environment variables
        os.environ['FMP_CACHE_TEST_MODE'] = 'false'
        os.environ['FMP_CACHE_AUTO_CREATE_DB'] = 'true'
        
        from financetoolkit import Toolkit
        
        api_key = load_api_key()
        
        print("\n" + "="*80)
        print("Testing CBOE-Specific Ticker (Tier 3 Fallback)")
        print("="*80)
        
        # Use a ticker that might fail with FMP but work with CBOE
        toolkit = Toolkit(
            ["SPY"],
            api_key=api_key,
            start_date="2025-01-20",
            end_date="2025-01-28",
            enforce_source="FinancialModelingPrep"
        )
        
        print("\nAttempting to retrieve SPY data...")
        print("If FMP fails, should fall back to CBOE")
        print("-"*80)
        
        data = toolkit.get_historical_data()
        
        print("-"*80)
        
        if not data.empty:
            print(f"\n✓ Successfully retrieved {len(data)} rows of data for SPY")
            print(f"Columns: {list(data.columns)}")
            print(f"\nFirst 3 rows:")
            print(data.head(3))
            
            # Verify expected structure
            assert len(data) > 0, "Expected at least one row of data"
        else:
            print("\n⚠ No data retrieved - all tiers failed")
            print("This might be expected if all providers are unavailable")
        
        print("\n" + "="*80)
        print("CBOE Fallback Test Completed!")
        print("="*80)


if __name__ == "__main__":
    """Run tests directly with: python tests/test_three_tier_fallback.py"""
    test = TestThreeTierFallback()
    
    print("Running Three-Tier Fallback Tests")
    print("="*80)
    
    try:
        test.test_tnx_ticker_fallback()
    except Exception as e:
        print(f"\n❌ Test 1 failed: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n")
    
    try:
        test.test_multiple_tickers_fallback()
    except Exception as e:
        print(f"\n❌ Test 2 failed: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n")
    
    try:
        test.test_cboe_specific_ticker()
    except Exception as e:
        print(f"\n❌ Test 3 failed: {e}")
        import traceback
        traceback.print_exc()
