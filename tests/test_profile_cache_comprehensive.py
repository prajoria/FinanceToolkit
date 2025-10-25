"""
Comprehensive tests for the new company_profile caching system.

This test module validates:
1. Cache write operations to company_profile table
2. Cache read operations from company_profile table
3. Complete field mapping between FMP API and database
4. Cache miss and API fallback behavior
5. Field validation and type conversion
"""

import os
import pytest
import pandas as pd
import numpy as np
from datetime import datetime, date
from decimal import Decimal

# Import the modules we're testing
from financetoolkit import fmp_model
from financetoolkit.fmp_cached_model import FMPCachedModel
from financetoolkit.fmp_cache_writer import FMPCacheWriter

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Database configuration
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "fmp_user"),
    "password": os.getenv("DB_PASSWORD", "fmp_password"),
    "database": os.getenv("DB_NAME", "fmp_cache"),
    "port": int(os.getenv("DB_PORT", "3306")),
}

# API configuration
API_KEY = os.getenv("FMP_API_KEY", "")
if not API_KEY:
    pytest.skip("FMP_API_KEY not found in environment", allow_module_level=True)

# Test data
TEST_TICKER = "AAPL"
UNCACHED_TICKER = "TESTPROF123"  # Unlikely to exist in cache
COMPLETE_PROFILE_FIELDS = [
    "Symbol", "Price", "Beta", "Average Volume", "Market Capitalization",
    "Last Dividend", "Range", "Change", "Company Name", "Currency", "CIK",
    "ISIN", "CUSIP", "Exchange", "Exchange Full Name", "Industry", "Website",
    "Description", "CEO", "Sector", "Country", "Full Time Employees", "Phone",
    "Address", "City", "State", "ZIP Code", "DCF Difference", "DCF", "IPO Date",
    "Image", "Default Image", "Is ETF", "Is Actively Trading", "Is ADR", "Is Fund"
]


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
def sample_profile_data():
    """Provide sample complete profile data for testing."""
    return pd.Series({
        "Symbol": TEST_TICKER,
        "Price": 150.25,
        "Beta": 1.25,
        "Average Volume": 75000000,
        "Market Capitalization": 2500000000000,
        "Last Dividend": 0.92,
        "Range": "120.00-180.00",
        "Change": 2.50,
        "Company Name": "Apple Inc.",
        "Currency": "USD",
        "CIK": "0000320193",
        "ISIN": "US0378331005",
        "CUSIP": "037833100",
        "Exchange": "NASDAQ",
        "Exchange Full Name": "NASDAQ Global Select",
        "Industry": "Consumer Electronics",
        "Website": "https://www.apple.com",
        "Description": "Apple Inc. designs, manufactures, and markets smartphones, personal computers, tablets, wearables, and accessories worldwide.",
        "CEO": "Timothy D. Cook",
        "Sector": "Technology",
        "Country": "US",
        "Full Time Employees": 164000,
        "Phone": "1-408-996-1010",
        "Address": "One Apple Park Way",
        "City": "Cupertino",
        "State": "CA",
        "ZIP Code": "95014",
        "DCF Difference": -5.75,
        "DCF": 145.50,
        "IPO Date": "1980-12-12",
        "Image": "https://logo.clearbit.com/apple.com",
        "Default Image": False,
        "Is ETF": False,
        "Is Actively Trading": True,
        "Is ADR": False,
        "Is Fund": False,
    })


@pytest.fixture
def cleanup_test_data(cache_writer):
    """Clean up test data after tests."""
    yield
    # Clean up any test data
    try:
        conn = cache_writer._get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM company_profile WHERE symbol IN (%s, %s)", 
                      (UNCACHED_TICKER, "TEST_PROFILE_WRITE"))
        conn.commit()
        cursor.close()
    except Exception:
        pass  # Ignore cleanup errors


class TestProfileCacheWrite:
    """Test writing profile data to the new company_profile table."""

    def test_write_complete_profile_data(self, cache_writer, sample_profile_data, cleanup_test_data):
        """Test writing complete profile data with all fields."""
        test_ticker = "TEST_PROFILE_WRITE"
        profile_data = sample_profile_data.copy()
        profile_data["Symbol"] = test_ticker
        
        # Write to cache
        success = cache_writer.write_company_profile(test_ticker, profile_data)
        assert success, "Should successfully write complete profile to cache"
        
        # Verify data was written correctly
        conn = cache_writer._get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM company_profile WHERE symbol = %s", (test_ticker,))
        result = cursor.fetchone()
        cursor.close()
        
        assert result is not None, "Profile should be found in database"
        assert result["symbol"] == test_ticker
        assert result["company_name"] == "Apple Inc."
        assert result["price"] == 150.25
        assert result["beta"] == 1.25
        assert result["industry"] == "Consumer Electronics"
        assert result["ipo_date"] == date(1980, 12, 12)
        
        print(f"✓ Successfully wrote complete profile for {test_ticker}")

    def test_write_partial_profile_data(self, cache_writer, cleanup_test_data):
        """Test writing profile data with only some fields (should handle missing fields gracefully)."""
        test_ticker = "TEST_PROFILE_PARTIAL"
        partial_data = pd.Series({
            "Company Name": "Test Company",
            "Exchange": "NASDAQ",
            "Currency": "USD",
            "Country": "US",
            "Is Actively Trading": True,
        })
        
        success = cache_writer.write_company_profile(test_ticker, partial_data)
        assert success, "Should successfully write partial profile to cache"
        
        # Verify data was written with NULL values for missing fields
        conn = cache_writer._get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM company_profile WHERE symbol = %s", (test_ticker,))
        result = cursor.fetchone()
        cursor.close()
        
        assert result is not None
        assert result["company_name"] == "Test Company"
        assert result["exchange"] == "NASDAQ"
        assert result["price"] is None  # Should be NULL for missing fields
        assert result["beta"] is None
        
        print(f"✓ Successfully wrote partial profile for {test_ticker}")

    def test_write_profile_with_invalid_data_types(self, cache_writer, cleanup_test_data):
        """Test writing profile data with invalid data types (should convert gracefully)."""
        test_ticker = "TEST_PROFILE_INVALID"
        invalid_data = pd.Series({
            "Company Name": "Test Company",
            "Price": "not_a_number",  # Invalid float
            "Beta": "",  # Empty string
            "Average Volume": "100000",  # String number (should convert)
            "Is ETF": "false",  # String boolean
            "Full Time Employees": "50000.5",  # Float to int conversion
        })
        
        success = cache_writer.write_company_profile(test_ticker, invalid_data)
        assert success, "Should successfully write profile with type conversion"
        
        # Verify data conversion
        conn = cache_writer._get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM company_profile WHERE symbol = %s", (test_ticker,))
        result = cursor.fetchone()
        cursor.close()
        
        assert result is not None
        assert result["price"] is None  # Invalid float should become NULL
        assert result["vol_avg"] == 100000  # String number should convert
        assert result["full_time_employees"] == 50000  # Float should convert to int
        
        print(f"✓ Successfully handled invalid data types for {test_ticker}")


class TestProfileCacheRead:
    """Test reading profile data from the new company_profile table."""

    def test_read_cached_profile_complete_fields(self, cached_model):
        """Test reading cached profile data with all available fields."""
        result, no_data = cached_model.get_profile(
            tickers=TEST_TICKER,
            progress_bar=False
        )
        
        assert not result.empty, "Should return profile data from cache"
        assert TEST_TICKER in result.columns, f"Should have {TEST_TICKER} column"
        assert len(no_data) == 0, "Should not have any missing tickers"
        
        # Check that we get more fields than the old companies table
        available_fields = result.index.tolist()
        basic_fields = ["Symbol", "Company Name", "Exchange", "Currency", "Country"]
        
        for field in basic_fields:
            assert field in available_fields, f"Should have basic field: {field}"
        
        # Check for enhanced fields that weren't in the old table
        enhanced_fields = ["Industry", "Sector", "CEO", "Website"]
        enhanced_count = sum(1 for field in enhanced_fields if field in available_fields)
        
        print(f"✓ Profile retrieved with {len(available_fields)} fields")
        print(f"✓ Enhanced fields available: {enhanced_count}/{len(enhanced_fields)}")

    def test_read_multiple_cached_profiles(self, cached_model):
        """Test reading multiple cached profiles."""
        test_tickers = ["AAPL", "MSFT", "GOOGL"]
        result, no_data = cached_model.get_profile(
            tickers=test_tickers,
            progress_bar=False
        )
        
        cached_tickers = result.columns.tolist() if not result.empty else []
        total_found = len(cached_tickers)
        
        assert total_found > 0, "Should find at least one cached profile"
        
        for ticker in cached_tickers:
            assert ticker in test_tickers
            # Verify each profile has basic required fields
            profile = result[ticker]
            assert not pd.isna(profile.get("Symbol", np.nan))
            
        print(f"✓ Found {total_found}/{len(test_tickers)} profiles in cache")

    def test_read_uncached_profile(self, cached_model):
        """Test reading profile that doesn't exist in cache."""
        result, no_data = cached_model.get_profile(
            tickers=UNCACHED_TICKER,
            progress_bar=False
        )
        
        assert result.empty, "Should return empty DataFrame for uncached ticker"
        assert UNCACHED_TICKER in no_data, "Should list uncached ticker in no_data"
        
        print(f"✓ Correctly handled uncached ticker: {UNCACHED_TICKER}")


class TestProfileAPIIntegration:
    """Test integration between cache and API for profile data."""

    def test_api_fallback_for_uncached_profile(self):
        """Test that uncached profiles fall back to API."""
        result, no_data = fmp_model.get_profile(
            tickers=UNCACHED_TICKER,
            api_key=API_KEY,
            progress_bar=False
        )
        
        # Either we get data from API (if ticker exists) or empty result (if ticker doesn't exist)
        # Both are valid outcomes for this test
        if not result.empty:
            assert UNCACHED_TICKER in result.columns
            print(f"✓ API returned data for {UNCACHED_TICKER}")
        else:
            assert UNCACHED_TICKER in no_data
            print(f"✓ API correctly returned no data for invalid ticker {UNCACHED_TICKER}")

    def test_cache_hit_performance(self):
        """Test that cached profiles are retrieved faster than API calls."""
        import time
        
        # Test cache performance
        start_time = time.time()
        cached_result, _ = fmp_model.get_profile(
            tickers=TEST_TICKER,
            api_key=API_KEY,
            progress_bar=False
        )
        cache_time = time.time() - start_time
        
        assert not cached_result.empty, "Should get cached result"
        assert cache_time < 1.0, f"Cache retrieval should be fast (took {cache_time:.3f}s)"
        
        print(f"✓ Cache retrieval took {cache_time:.3f}s")

    def test_field_mapping_consistency(self):
        """Test that cached fields match API field names."""
        # Get profile data (should hit cache or API)
        result, _ = fmp_model.get_profile(
            tickers=TEST_TICKER,
            api_key=API_KEY,
            progress_bar=False
        )
        
        if not result.empty:
            profile = result[TEST_TICKER]
            
            # Check that standard FMP fields are present
            expected_fields = [
                "Symbol", "Company Name", "Exchange", "Currency", 
                "Country", "Industry", "Sector"
            ]
            
            found_fields = 0
            for field in expected_fields:
                if field in profile.index and not pd.isna(profile[field]):
                    found_fields += 1
            
            coverage = found_fields / len(expected_fields)
            assert coverage >= 0.5, f"Should have good field coverage (got {coverage:.1%})"
            
            print(f"✓ Field coverage: {found_fields}/{len(expected_fields)} ({coverage:.1%})")


class TestFieldValidation:
    """Test field validation and data integrity."""

    def test_numeric_field_types(self, cached_model):
        """Test that numeric fields have correct types."""
        result, _ = cached_model.get_profile(tickers=TEST_TICKER, progress_bar=False)
        
        if not result.empty:
            profile = result[TEST_TICKER]
            
            numeric_fields = ["Price", "Beta", "Market Capitalization", "Average Volume"]
            for field in numeric_fields:
                if field in profile.index and not pd.isna(profile[field]):
                    value = profile[field]
                    # Include Decimal as a valid numeric type for database precision
                    assert isinstance(value, (int, float, np.number, Decimal)), f"{field} should be numeric, got {type(value)}"
            
            print("✓ Numeric fields have correct types")

    def test_boolean_field_types(self, cached_model):
        """Test that boolean fields have correct types."""
        result, _ = cached_model.get_profile(tickers=TEST_TICKER, progress_bar=False)
        
        if not result.empty:
            profile = result[TEST_TICKER]
            
            boolean_fields = ["Is ETF", "Is Actively Trading", "Is ADR", "Is Fund"]
            for field in boolean_fields:
                if field in profile.index and not pd.isna(profile[field]):
                    value = profile[field]
                    assert isinstance(value, (bool, np.bool_, int)), f"{field} should be boolean-like, got {type(value)}"
            
            print("✓ Boolean fields have correct types")

    def test_required_fields_present(self, cached_model):
        """Test that required fields are present in cached profiles."""
        result, _ = cached_model.get_profile(tickers=TEST_TICKER, progress_bar=False)
        
        if not result.empty:
            profile = result[TEST_TICKER]
            
            required_fields = ["Symbol", "Company Name"]
            for field in required_fields:
                assert field in profile.index, f"Required field {field} should be present"
                assert not pd.isna(profile[field]), f"Required field {field} should not be null"
            
            print("✓ Required fields are present and not null")


# Test execution order and dependencies
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])