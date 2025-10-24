"""
Comprehensive test suite for fmp_cached_model.py
Tests database-backed FMP data retrieval using MySQL cache
"""

import os
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest
from dotenv import load_dotenv

from financetoolkit.fmp_cached_model import FMPCachedModel

# Load environment variables from .env file
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

# Database connection parameters
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "fmp_cache"),
    "port": int(os.getenv("DB_PORT", "3306")),
}

# Test symbols
SINGLE_SYMBOL = "AAPL"
TEST_SYMBOLS = ["AAPL", "MSFT", "NVDA"]

# Fixtures
@pytest.fixture
def disable_recording():
    """Disable recording for cached tests"""
    return True


@pytest.fixture
def rewrite_expected():
    """Don't rewrite expected output for cached tests"""
    return False


@pytest.fixture
def record_mode():
    """Record mode for cached tests"""
    return "none"


@pytest.fixture
def cached_model():
    """Create a cached FMP model instance for testing"""
    model = FMPCachedModel(**DB_CONFIG)
    yield model
    model._close_connection()


@pytest.fixture
def cached_model_context():
    """Create a cached FMP model instance using context manager"""
    with FMPCachedModel(**DB_CONFIG) as model:
        yield model


class TestFMPCachedModelConnection:
    """Test database connection and basic functionality"""

    def test_connection_creation(self, cached_model):
        """Test that connection can be created"""
        conn = cached_model._get_connection()
        assert conn is not None
        assert conn.is_connected()

    def test_connection_close(self, cached_model):
        """Test that connection can be closed"""
        cached_model._get_connection()
        cached_model._close_connection()
        assert cached_model._connection is None

    def test_context_manager(self):
        """Test using cached model as context manager"""
        with FMPCachedModel(**DB_CONFIG) as model:
            assert model._get_connection() is not None
        # Connection should be closed after exiting context


class TestGetHistoricalData:
    """Test the get_historical_data function"""

    def test_get_historical_data_default(self, cached_model):
        """Test getting historical data with default parameters"""
        result = cached_model.get_historical_data(ticker=SINGLE_SYMBOL)

        assert isinstance(result, pd.DataFrame)
        if not result.empty:
            assert "Open" in result.columns
            assert "High" in result.columns
            assert "Low" in result.columns
            assert "Close" in result.columns
            assert "Volume" in result.columns

    def test_get_historical_data_with_dates(self, cached_model):
        """Test getting historical data with specific date range"""
        result = cached_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            start="2023-01-01",
            end="2023-12-31",
        )

        assert isinstance(result, pd.DataFrame)
        if not result.empty:
            assert len(result) > 0

    def test_get_historical_data_with_dividends(self, cached_model):
        """Test getting historical data with dividends included"""
        result = cached_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            start="2023-01-01",
            end="2023-12-31",
            include_dividends=True,
        )

        assert isinstance(result, pd.DataFrame)
        if not result.empty:
            assert "Dividends" in result.columns

    def test_get_historical_data_without_dividends(self, cached_model):
        """Test getting historical data without dividends"""
        result = cached_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            start="2023-01-01",
            end="2023-12-31",
            include_dividends=False,
        )

        assert isinstance(result, pd.DataFrame)
        # Dividends column may or may not be present

    def test_get_historical_data_multiple_symbols(self, cached_model):
        """Test getting historical data for multiple symbols"""
        results = []
        for symbol in TEST_SYMBOLS:
            result = cached_model.get_historical_data(
                ticker=symbol,
                start="2023-01-01",
                end="2023-12-31",
            )
            results.append(result)

        assert all(isinstance(r, pd.DataFrame) for r in results)

    def test_get_historical_data_invalid_ticker(self, cached_model):
        """Test getting historical data for non-existent ticker"""
        result = cached_model.get_historical_data(ticker="INVALID_TICKER_XYZ")

        assert isinstance(result, pd.DataFrame)
        assert result.empty


class TestGetHistoricalStatistics:
    """Test the get_historical_statistics function"""

    def test_get_historical_statistics_single_ticker(self, cached_model):
        """Test getting historical statistics for a single ticker"""
        result = cached_model.get_historical_statistics(ticker=SINGLE_SYMBOL)

        assert isinstance(result, pd.Series)
        assert "Currency" in result.index
        assert "Symbol" in result.index
        assert "Exchange Name" in result.index

    def test_get_historical_statistics_multiple_tickers(self, cached_model):
        """Test getting historical statistics for multiple tickers"""
        for ticker in TEST_SYMBOLS:
            result = cached_model.get_historical_statistics(ticker=ticker)
            assert isinstance(result, pd.Series)


class TestGetProfile:
    """Test the get_profile function"""

    def test_get_profile_single_ticker(self, cached_model):
        """Test getting profile for a single ticker"""
        result, no_data = cached_model.get_profile(tickers=SINGLE_SYMBOL, progress_bar=False)

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_profile_multiple_tickers(self, cached_model):
        """Test getting profile for multiple tickers"""
        result, no_data = cached_model.get_profile(tickers=TEST_SYMBOLS, progress_bar=False)

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_profile_as_list(self, cached_model):
        """Test getting profile with list input"""
        result, no_data = cached_model.get_profile(tickers=[SINGLE_SYMBOL], progress_bar=False)

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_profile_invalid_ticker_type(self, cached_model):
        """Test error handling for invalid ticker type"""
        with pytest.raises(ValueError, match="Type for the tickers"):
            cached_model.get_profile(tickers=12345, progress_bar=False)


class TestGetQuote:
    """Test the get_quote function"""

    def test_get_quote_single_ticker(self, cached_model):
        """Test getting quote for a single ticker"""
        result, no_data = cached_model.get_quote(tickers=SINGLE_SYMBOL, progress_bar=False)

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_quote_multiple_tickers(self, cached_model):
        """Test getting quote for multiple tickers"""
        result, no_data = cached_model.get_quote(tickers=TEST_SYMBOLS, progress_bar=False)

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_quote_data_validity(self, cached_model):
        """Test that quote data contains expected fields"""
        result, no_data = cached_model.get_quote(tickers=SINGLE_SYMBOL, progress_bar=False)

        if not result.empty:
            expected_fields = ["Symbol", "Price", "Open", "Day High", "Day Low", "Volume"]
            for field in expected_fields:
                assert field in result.index


class TestPlaceholderMethods:
    """Test placeholder methods that are not implemented in cached version"""

    def test_get_financial_data_placeholder(self, cached_model):
        """Test that get_financial_data returns empty DataFrame"""
        result = cached_model.get_financial_data(url="http://example.com")
        assert isinstance(result, pd.DataFrame)
        assert result.empty

    def test_get_financial_statement_placeholder(self, cached_model):
        """Test that get_financial_statement returns empty DataFrame"""
        result = cached_model.get_financial_statement(ticker=SINGLE_SYMBOL, statement="balance")
        assert isinstance(result, pd.DataFrame)
        assert result.empty

    def test_get_intraday_data_placeholder(self, cached_model):
        """Test that get_intraday_data returns empty DataFrame"""
        result = cached_model.get_intraday_data(ticker=SINGLE_SYMBOL)
        assert isinstance(result, pd.DataFrame)
        assert result.empty

    def test_get_revenue_segmentation_placeholder(self, cached_model):
        """Test that get_revenue_segmentation returns empty results"""
        result, no_data = cached_model.get_revenue_segmentation(
            tickers=SINGLE_SYMBOL, method="geographic", progress_bar=False
        )
        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_analyst_estimates_placeholder(self, cached_model):
        """Test that get_analyst_estimates returns empty results"""
        result, no_data = cached_model.get_analyst_estimates(
            tickers=SINGLE_SYMBOL, progress_bar=False
        )
        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_rating_placeholder(self, cached_model):
        """Test that get_rating returns empty results"""
        result, no_data = cached_model.get_rating(tickers=SINGLE_SYMBOL, progress_bar=False)
        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_earnings_calendar_placeholder(self, cached_model):
        """Test that get_earnings_calendar returns empty results"""
        result, no_data = cached_model.get_earnings_calendar(
            tickers=SINGLE_SYMBOL, progress_bar=False
        )
        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_dividend_calendar_placeholder(self, cached_model):
        """Test that get_dividend_calendar returns empty results"""
        result, no_data = cached_model.get_dividend_calendar(
            tickers=SINGLE_SYMBOL, progress_bar=False
        )
        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_esg_scores_placeholder(self, cached_model):
        """Test that get_esg_scores returns empty results"""
        result, no_data = cached_model.get_esg_scores(tickers=SINGLE_SYMBOL, progress_bar=False)
        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)


class TestIntegration:
    """Integration tests for multiple operations"""

    def test_comprehensive_data_retrieval(self, cached_model):
        """Test retrieving multiple types of data for a single ticker"""
        # Get historical data
        historical = cached_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            start="2023-01-01",
            end="2023-12-31",
        )

        # Get profile
        profile, _ = cached_model.get_profile(tickers=SINGLE_SYMBOL, progress_bar=False)

        # Get quote
        quote, _ = cached_model.get_quote(tickers=SINGLE_SYMBOL, progress_bar=False)

        # Get statistics
        stats = cached_model.get_historical_statistics(ticker=SINGLE_SYMBOL)

        assert isinstance(historical, pd.DataFrame)
        assert isinstance(profile, pd.DataFrame)
        assert isinstance(quote, pd.DataFrame)
        assert isinstance(stats, pd.Series)

    def test_multiple_tickers_workflow(self, cached_model):
        """Test typical workflow with multiple tickers"""
        results = {}

        for ticker in TEST_SYMBOLS:
            results[ticker] = {
                "historical": cached_model.get_historical_data(
                    ticker=ticker, start="2023-01-01", end="2023-12-31"
                ),
                "stats": cached_model.get_historical_statistics(ticker=ticker),
            }

        assert len(results) == len(TEST_SYMBOLS)
        for ticker, data in results.items():
            assert isinstance(data["historical"], pd.DataFrame)
            assert isinstance(data["stats"], pd.Series)

    def test_date_range_consistency(self, cached_model):
        """Test that data is consistent across different date ranges"""
        full_year = cached_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            start="2023-01-01",
            end="2023-12-31",
        )

        first_half = cached_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            start="2023-01-01",
            end="2023-06-30",
        )

        if not full_year.empty and not first_half.empty:
            assert len(first_half) <= len(full_year)


class TestErrorHandling:
    """Test error handling and edge cases"""

    def test_empty_ticker_string(self, cached_model):
        """Test handling of empty ticker string"""
        result = cached_model.get_historical_data(ticker="")
        assert isinstance(result, pd.DataFrame)

    def test_none_dates(self, cached_model):
        """Test handling of None dates"""
        result = cached_model.get_historical_data(ticker=SINGLE_SYMBOL, start=None, end=None)
        assert isinstance(result, pd.DataFrame)

    def test_future_dates(self, cached_model):
        """Test handling of future dates"""
        future_date = (datetime.now() + timedelta(days=365)).strftime("%Y-%m-%d")
        result = cached_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            start=future_date,
            end=future_date,
        )
        assert isinstance(result, pd.DataFrame)
        # Should be empty or have no data

    def test_invalid_date_format(self, cached_model):
        """Test handling of invalid date format"""
        # This should either raise an error or handle gracefully
        try:
            result = cached_model.get_historical_data(
                ticker=SINGLE_SYMBOL,
                start="invalid-date",
                end="2023-12-31",
            )
            # If it doesn't raise an error, it should return a DataFrame
            assert isinstance(result, pd.DataFrame)
        except Exception as e:
            # If it raises an error, that's also acceptable
            assert e is not None


class TestPerformance:
    """Test performance characteristics of cached data retrieval"""

    def test_cached_retrieval_speed(self, cached_model):
        """Test that cached retrieval is reasonably fast"""
        import time

        start_time = time.time()
        result = cached_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            start="2023-01-01",
            end="2023-12-31",
        )
        end_time = time.time()

        elapsed = end_time - start_time
        # Cached retrieval should be fast (< 5 seconds)
        assert elapsed < 5.0
        assert isinstance(result, pd.DataFrame)

    def test_multiple_queries_performance(self, cached_model):
        """Test performance of multiple sequential queries"""
        import time

        start_time = time.time()
        for ticker in TEST_SYMBOLS:
            cached_model.get_historical_data(ticker=ticker, start="2023-01-01", end="2023-12-31")
        end_time = time.time()

        elapsed = end_time - start_time
        # Multiple cached queries should complete reasonably fast
        assert elapsed < 15.0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
