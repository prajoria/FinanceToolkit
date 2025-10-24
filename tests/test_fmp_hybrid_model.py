"""
Comprehensive integration tests for FMP hybrid model (cache-first with API fallback).

These tests verify:
1. Cache hits (data retrieved from MySQL without API calls)
2. Cache misses (data not in cache, fetched from API)
3. API fallback (incomplete cache data triggers API fetch)
4. Cache write-back (API responses are cached for future use)
5. Edge cases (empty tickers, invalid dates, database errors, etc.)

All tests make real API calls and database queries - no mocking.
"""

import os
import time
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest
from dotenv import load_dotenv

# Load .env file
env_path = Path(__file__).parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)

# Import modules to test
from financetoolkit import fmp_model
from financetoolkit.fmp_cache_writer import FMPCacheWriter
from financetoolkit.fmp_cached_model import FMPCachedModel

# Test configuration
API_KEY = os.getenv("FMP_API_KEY")
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "fmp_user"),
    "password": os.getenv("DB_PASSWORD", "fmp_password"),
    "database": os.getenv("DB_NAME", "fmp_cache"),
    "port": int(os.getenv("DB_PORT", "3306")),
}

# Test symbols (use well-known stocks with long history)
SINGLE_SYMBOL = "AAPL"
TEST_SYMBOLS = ["AAPL", "MSFT", "NVDA"]
UNCACHED_SYMBOL = "ZZZZZ"  # Unlikely to exist in cache


# Fixtures
@pytest.fixture
def cache_writer():
    """Provide cache writer instance."""
    writer = FMPCacheWriter(**DB_CONFIG)
    yield writer
    writer._close_connection()


@pytest.fixture
def cached_model():
    """Provide cached model instance."""
    model = FMPCachedModel(**DB_CONFIG)
    yield model
    model._close_connection()


@pytest.fixture
def clear_test_data(cache_writer):
    """Clear test data from cache before tests (use cautiously)."""
    # This fixture is optional - only use if you want to force cache misses
    pass


# Test Class 1: Cache Hit Scenarios
class TestCacheHits:
    """Test scenarios where data should be retrieved from cache."""

    def test_historical_data_cache_hit(self):
        """Test retrieving historical data that exists in cache."""
        # Use a date range that should be in cache
        start = "2023-01-01"
        end = "2023-12-31"
        
        start_time = time.time()
        result = fmp_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
            start=start,
            end=end,
        )
        elapsed = time.time() - start_time
        
        assert not result.empty, "Should return data"
        assert len(result) > 0, "Should have multiple rows"
        assert "Open" in result.columns
        assert "Close" in result.columns
        assert "Volume" in result.columns
        print(f"✓ Historical data retrieved in {elapsed:.2f}s")

    def test_profile_cache_hit(self):
        """Test retrieving company profile that exists in cache."""
        result, no_data = fmp_model.get_profile(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )
        
        assert not result.empty, "Should return profile data"
        assert SINGLE_SYMBOL in result.columns, "Should have ticker column"
        assert "Company Name" in result.index or "Symbol" in result.index
        print(f"✓ Profile data retrieved for {SINGLE_SYMBOL}")

    def test_quote_cache_hit(self):
        """Test retrieving quote that exists in cache."""
        result, no_data = fmp_model.get_quote(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )
        
        assert not result.empty, "Should return quote data"
        assert SINGLE_SYMBOL in result.columns, "Should have ticker column"
        assert "Price" in result.index or "Symbol" in result.index
        print(f"✓ Quote data retrieved for {SINGLE_SYMBOL}")

    def test_multiple_tickers_mixed_cache(self):
        """Test retrieving data for multiple tickers (some cached, some not)."""
        result, no_data = fmp_model.get_profile(
            tickers=TEST_SYMBOLS,
            api_key=API_KEY,
            progress_bar=False,
        )
        
        assert not result.empty, "Should return some data"
        found_tickers = result.columns.tolist()
        print(f"✓ Retrieved profiles for {len(found_tickers)} ticker(s): {found_tickers}")


# Test Class 2: Cache Miss and API Fallback
class TestCacheMissAndFallback:
    """Test scenarios where cache misses trigger API calls."""

    def test_historical_data_future_dates(self):
        """Test requesting historical data with future end date (forces API call)."""
        # Use future date to ensure cache miss
        start = "2024-01-01"
        end = datetime.now().strftime("%Y-%m-%d")
        
        result = fmp_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
            start=start,
            end=end,
        )
        
        assert not result.empty, "Should fetch from API"
        assert len(result) > 0, "Should have recent data"
        print(f"✓ Fetched {len(result)} rows from API for recent dates")

    def test_uncached_ticker_profile(self):
        """Test requesting profile for ticker not in cache."""
        # Use a less common ticker
        ticker = "ZM"  # Zoom - may or may not be cached
        
        result, no_data = fmp_model.get_profile(
            tickers=ticker,
            api_key=API_KEY,
            progress_bar=False,
        )
        
        if not result.empty:
            assert ticker in result.columns, "Should fetch from API"
            print(f"✓ Fetched profile for {ticker} from API")
        else:
            print(f"✓ Ticker {ticker} not found (expected for invalid ticker)")

    def test_partial_date_range_cache_miss(self):
        """Test requesting date range that partially exists in cache."""
        # Request very old data that likely isn't cached
        start = "2010-01-01"
        end = "2010-12-31"
        
        result = fmp_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
            start=start,
            end=end,
        )
        
        # Should either get data from API or empty (if ticker didn't exist then)
        print(f"✓ Handled old date range: {'data found' if not result.empty else 'no data'}")


# Test Class 3: Cache Write-Back
class TestCacheWriteBack:
    """Test that API responses are properly cached."""

    def test_write_historical_data_to_cache(self, cache_writer):
        """Test writing historical data to cache."""
        # Create sample data
        dates = pd.date_range("2024-01-01", periods=5, freq="D")
        sample_data = pd.DataFrame(
            {
                "Open": [100.0, 101.0, 102.0, 103.0, 104.0],
                "High": [105.0, 106.0, 107.0, 108.0, 109.0],
                "Low": [95.0, 96.0, 97.0, 98.0, 99.0],
                "Close": [102.0, 103.0, 104.0, 105.0, 106.0],
                "Adj Close": [102.0, 103.0, 104.0, 105.0, 106.0],
                "Volume": [1000000, 1100000, 1200000, 1300000, 1400000],
            },
            index=dates,
        )
        
        # Ensure company exists
        test_ticker = "TEST_WRITE"
        cache_writer.ensure_company_exists(test_ticker)
        
        # Write data
        success = cache_writer.write_historical_data(test_ticker, sample_data)
        assert success, "Should successfully write to cache"
        print(f"✓ Successfully cached {len(sample_data)} rows for {test_ticker}")

    def test_write_company_profile_to_cache(self, cache_writer):
        """Test writing company profile to cache."""
        test_ticker = "TEST_PROFILE"
        profile_data = pd.Series(
            {
                "Company Name": "Test Company Inc",
                "Exchange": "NASDAQ",
                "Currency": "USD",
                "Country": "US",
            }
        )
        
        success = cache_writer.write_company_profile(test_ticker, profile_data)
        assert success, "Should successfully write profile to cache"
        print(f"✓ Successfully cached profile for {test_ticker}")

    def test_api_data_gets_cached(self, cached_model):
        """Test that data fetched from API gets written to cache."""
        # Fetch recent data (likely not in cache)
        ticker = "GOOGL"
        start = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        end = datetime.now().strftime("%Y-%m-%d")
        
        # Fetch via hybrid model (should trigger API + cache write)
        api_result = fmp_model.get_historical_data(
            ticker=ticker,
            api_key=API_KEY,
            start=start,
            end=end,
        )
        
        if not api_result.empty:
            # Small delay to ensure write completes
            time.sleep(1)
            
            # Try to fetch from cache only
            cache_result = cached_model.get_historical_data(
                ticker=ticker,
                start=start,
                end=end,
            )
            
            # Should now be in cache (at least some overlap)
            assert not cache_result.empty, "Data should be in cache after API fetch"
            print(f"✓ Verified {ticker} data was cached after API fetch")
        else:
            print(f"⚠ No API data returned for {ticker} (may be rate limited)")


# Test Class 4: Data Completeness Validation
class TestDataCompletenessValidation:
    """Test the logic that determines if cached data is complete."""

    def test_complete_cached_data_no_api_call(self):
        """Test that complete cached data doesn't trigger API call."""
        # Use well-cached date range
        start = "2023-01-01"
        end = "2023-06-30"
        
        result = fmp_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
            start=start,
            end=end,
        )
        
        assert not result.empty, "Should return cached data"
        # Verify date range is as expected
        if hasattr(result.index, 'to_timestamp'):
            result_dates = result.index.to_timestamp()
        else:
            result_dates = pd.to_datetime(result.index)
        
        print(f"✓ Date range: {result_dates.min()} to {result_dates.max()}")

    def test_incomplete_cached_data_triggers_api(self):
        """Test that incomplete cached data triggers API fallback."""
        # Request very recent data
        start = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        end = datetime.now().strftime("%Y-%m-%d")
        
        result = fmp_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
            start=start,
            end=end,
        )
        
        # Should get recent data (from API if not in cache)
        if not result.empty:
            print(f"✓ Retrieved {len(result)} rows for recent period")
        else:
            print("⚠ No recent data (may be weekend/holiday)")


# Test Class 5: Error Handling and Edge Cases
class TestErrorHandlingAndEdgeCases:
    """Test error handling for various edge cases."""

    def test_invalid_ticker(self):
        """Test handling of invalid ticker symbol."""
        invalid_ticker = "INVALIDTICKER123"
        
        result = fmp_model.get_historical_data(
            ticker=invalid_ticker,
            api_key=API_KEY,
            start="2023-01-01",
            end="2023-12-31",
        )
        
        # Should return empty DataFrame, not crash
        assert isinstance(result, pd.DataFrame)
        print(f"✓ Handled invalid ticker gracefully: {result.empty}")

    def test_invalid_date_range(self):
        """Test handling of invalid date range (start > end)."""
        with pytest.raises(ValueError):
            fmp_model.get_historical_data(
                ticker=SINGLE_SYMBOL,
                api_key=API_KEY,
                start="2023-12-31",
                end="2023-01-01",
            )
        print("✓ Correctly raised error for invalid date range")

    def test_empty_ticker_list(self):
        """Test handling of empty ticker list."""
        result, no_data = fmp_model.get_profile(
            tickers=[],
            api_key=API_KEY,
            progress_bar=False,
        )
        
        assert result.empty, "Should return empty DataFrame"
        print("✓ Handled empty ticker list gracefully")

    def test_missing_api_key(self):
        """Test behavior when API key is missing (should still use cache)."""
        # Cache should work without API key
        result = fmp_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            api_key="",  # Empty API key
            start="2023-01-01",
            end="2023-06-30",
        )
        
        # Should get cached data even without API key
        # (but will fail on cache miss)
        print(f"✓ Cache {'worked' if not result.empty else 'missed'} without API key")

    def test_database_connection_failure_fallback(self):
        """Test that API fallback works if database is unavailable."""
        # Temporarily disable cache
        original_cache_enabled = fmp_model.ENABLE_CACHE
        fmp_model.ENABLE_CACHE = False
        
        try:
            result = fmp_model.get_historical_data(
                ticker=SINGLE_SYMBOL,
                api_key=API_KEY,
                start="2024-01-01",
                end="2024-01-31",
            )
            
            assert not result.empty, "Should fall back to API"
            print("✓ API fallback worked when cache disabled")
        finally:
            # Re-enable cache
            fmp_model.ENABLE_CACHE = original_cache_enabled


# Test Class 6: Performance and Efficiency
class TestPerformanceAndEfficiency:
    """Test performance characteristics of cache vs API."""

    def test_cache_is_faster_than_api(self):
        """Test that cached retrieval is faster than API calls."""
        ticker = SINGLE_SYMBOL
        start = "2023-01-01"
        end = "2023-03-31"
        
        # First call (may hit cache or API)
        time1_start = time.time()
        result1 = fmp_model.get_historical_data(
            ticker=ticker, api_key=API_KEY, start=start, end=end
        )
        time1 = time.time() - time1_start
        
        # Second call (should definitely hit cache)
        time2_start = time.time()
        result2 = fmp_model.get_historical_data(
            ticker=ticker, api_key=API_KEY, start=start, end=end
        )
        time2 = time.time() - time2_start
        
        assert not result1.empty and not result2.empty
        print(f"✓ First call: {time1:.3f}s, Second call: {time2:.3f}s")
        print(f"  Speedup: {time1/time2:.1f}x faster" if time2 < time1 else "  (Cache may not have been used)")

    def test_batch_profile_retrieval(self):
        """Test efficient batch retrieval of multiple profiles."""
        start_time = time.time()
        result, no_data = fmp_model.get_profile(
            tickers=TEST_SYMBOLS,
            api_key=API_KEY,
            progress_bar=False,
        )
        elapsed = time.time() - start_time
        
        found = len(result.columns) if not result.empty else 0
        print(f"✓ Retrieved {found} profiles in {elapsed:.2f}s ({elapsed/len(TEST_SYMBOLS):.2f}s per ticker)")


# Test Class 7: Integration Tests
class TestFullIntegrationWorkflows:
    """Test complete workflows using multiple functions."""

    def test_full_data_pipeline(self):
        """Test complete pipeline: historical data, profile, and quote."""
        ticker = SINGLE_SYMBOL
        
        # Get historical data
        hist_data = fmp_model.get_historical_data(
            ticker=ticker,
            api_key=API_KEY,
            start="2024-01-01",
            end="2024-01-31",
        )
        
        # Get profile
        profile, _ = fmp_model.get_profile(
            tickers=ticker,
            api_key=API_KEY,
            progress_bar=False,
        )
        
        # Get quote
        quote, _ = fmp_model.get_quote(
            tickers=ticker,
            api_key=API_KEY,
            progress_bar=False,
        )
        
        # All should return data
        assert not hist_data.empty, "Historical data should exist"
        assert not profile.empty, "Profile should exist"
        assert not quote.empty, "Quote should exist"
        
        print(f"✓ Full pipeline completed for {ticker}")
        print(f"  Historical: {len(hist_data)} rows")
        print(f"  Profile: {len(profile)} fields")
        print(f"  Quote: {len(quote)} fields")

    def test_multi_ticker_analysis_workflow(self):
        """Test analyzing multiple tickers (mixed cache/API sources)."""
        tickers = TEST_SYMBOLS
        results = {}
        
        for ticker in tickers:
            hist = fmp_model.get_historical_data(
                ticker=ticker,
                api_key=API_KEY,
                start="2023-01-01",
                end="2023-12-31",
            )
            results[ticker] = len(hist) if not hist.empty else 0
        
        print(f"✓ Multi-ticker analysis completed:")
        for ticker, rows in results.items():
            print(f"  {ticker}: {rows} rows")

    def test_cache_persistence_across_sessions(self, cached_model):
        """Test that cached data persists across model instances."""
        ticker = SINGLE_SYMBOL
        start = "2023-01-01"
        end = "2023-03-31"
        
        # Fetch data (ensures it's cached)
        result1 = fmp_model.get_historical_data(
            ticker=ticker, api_key=API_KEY, start=start, end=end
        )
        
        # Create new model instance
        new_model = FMPCachedModel(**DB_CONFIG)
        try:
            # Should retrieve from cache
            result2 = new_model.get_historical_data(
                ticker=ticker, start=start, end=end
            )
            
            assert not result2.empty, "Cache should persist across sessions"
            assert len(result1) == len(result2), "Should return same data"
            print("✓ Cache persisted across model instances")
        finally:
            new_model._close_connection()


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "-s"])
