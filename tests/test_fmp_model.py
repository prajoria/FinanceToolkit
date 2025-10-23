"""FMP Model Tests - Integration Tests with Real API Calls"""

# ruff: noqa
# pylint: disable=missing-function-docstring
# cd FinanceToolkit && .venv/bin/pytest tests/test_fmp_model.py -v --tb=short
import os
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from financetoolkit import fmp_model

# Test symbols
TEST_SYMBOLS = ["AAPL", "MSFT", "NVDA"]
SINGLE_SYMBOL = "AAPL"

# Load API key from .env file
def load_api_key_from_env():
    """Load FMP_API_KEY from .env file"""
    env_file = Path(__file__).parent.parent / ".env"
    if env_file.exists():
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    if key.strip() == 'FMP_API_KEY':
                        return value.strip()
    return os.getenv("FMP_API_KEY", "")

API_KEY = load_api_key_from_env()

# Skip all tests if no API key is provided
pytestmark = [
    pytest.mark.skipif(
        not API_KEY, reason="FMP_API_KEY environment variable not set"
    ),
]

# Add conftest fixtures
@pytest.fixture
def disable_recording():
    """Disable recording for integration tests"""
    return True

@pytest.fixture
def rewrite_expected():
    """Don't rewrite expected output for integration tests"""
    return False


class TestGetFinancialData:
    """Test the get_financial_data function"""

    def test_get_financial_data_valid_url(self):
        """Test get_financial_data with a valid URL"""
        url = f"https://financialmodelingprep.com/stable/profile?symbol={SINGLE_SYMBOL}&apikey={API_KEY}"
        result = fmp_model.get_financial_data(url=url)

        assert isinstance(result, pd.DataFrame)
        assert not result.empty

    def test_get_financial_data_raw_json(self):
        """Test get_financial_data with raw=True"""
        url = f"https://financialmodelingprep.com/stable/profile?symbol={SINGLE_SYMBOL}&apikey={API_KEY}"
        result = fmp_model.get_financial_data(url=url, raw=True)

        assert isinstance(result, (dict, list))

    def test_get_financial_data_invalid_api_key(self):
        """Test get_financial_data with invalid API key"""
        url = f"https://financialmodelingprep.com/stable/profile?symbol={SINGLE_SYMBOL}&apikey=INVALID_KEY"
        result = fmp_model.get_financial_data(url=url)

        assert isinstance(result, pd.DataFrame)
        assert "INVALID API KEY" in result.columns or result.empty

    def test_get_financial_data_limit_reach(self):
        """Test get_financial_data handles rate limit"""
        url = f"https://financialmodelingprep.com/stable/profile?symbol={SINGLE_SYMBOL}&apikey={API_KEY}"
        # This test just verifies the function doesn't crash on rate limits
        result = fmp_model.get_financial_data(
            url=url, sleep_timer=False, user_subscription="Free"
        )

        assert isinstance(result, pd.DataFrame)


class TestGetFinancialStatement:
    """Test the get_financial_statement function"""

    def test_get_balance_sheet_annual(self):
        """Test getting annual balance sheet"""
        result = fmp_model.get_financial_statement(
            ticker=SINGLE_SYMBOL,
            statement="balance",
            api_key=API_KEY,
            quarter=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert not result.empty
        assert result.shape[1] > 0  # Has at least one period

    def test_get_income_statement_quarterly(self):
        """Test getting quarterly income statement"""
        result = fmp_model.get_financial_statement(
            ticker=SINGLE_SYMBOL,
            statement="income",
            api_key=API_KEY,
            quarter=True,
        )

        assert isinstance(result, pd.DataFrame)
        assert not result.empty
        assert result.shape[1] > 0

    def test_get_cashflow_statement_annual(self):
        """Test getting annual cash flow statement"""
        result = fmp_model.get_financial_statement(
            ticker=SINGLE_SYMBOL,
            statement="cashflow",
            api_key=API_KEY,
            quarter=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert not result.empty

    def test_get_financial_statement_with_dates(self):
        """Test getting financial statement with start and end dates"""
        result = fmp_model.get_financial_statement(
            ticker=SINGLE_SYMBOL,
            statement="income",
            api_key=API_KEY,
            quarter=False,
            start_date="2020-01-01",
            end_date="2023-12-31",
            user_subscription="Free",
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_financial_statement_invalid_statement(self):
        """Test error handling for invalid statement type"""
        with pytest.raises(ValueError, match="Please choose either"):
            fmp_model.get_financial_statement(
                ticker=SINGLE_SYMBOL,
                statement="invalid",
                api_key=API_KEY,
            )

    def test_get_financial_statement_no_api_key(self):
        """Test error handling when no API key provided"""
        with pytest.raises(ValueError, match="Please enter an API key"):
            fmp_model.get_financial_statement(
                ticker=SINGLE_SYMBOL,
                statement="balance",
                api_key="",
            )


class TestGetHistoricalData:
    """Test the get_historical_data function"""

    def test_get_historical_data_default(self):
        """Test getting historical data with defaults"""
        result = fmp_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
        )

        assert isinstance(result, pd.DataFrame)
        assert not result.empty
        assert "Open" in result.columns
        assert "Close" in result.columns
        assert "High" in result.columns
        assert "Low" in result.columns
        assert "Volume" in result.columns

    def test_get_historical_data_with_dates(self):
        """Test getting historical data with specific date range"""
        start = "2023-01-01"
        end = "2023-12-31"
        result = fmp_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
            start=start,
            end=end,
        )

        assert isinstance(result, pd.DataFrame)
        assert not result.empty

    def test_get_historical_data_with_dividends(self):
        """Test getting historical data including dividends"""
        result = fmp_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
            start="2023-01-01",
            end="2023-12-31",
            include_dividends=True,
        )

        assert isinstance(result, pd.DataFrame)
        if not result.empty:
            assert "Dividends" in result.columns

    def test_get_historical_data_without_dividends(self):
        """Test getting historical data without dividends"""
        result = fmp_model.get_historical_data(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
            start="2023-01-01",
            end="2023-12-31",
            include_dividends=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_historical_data_invalid_date_range(self):
        """Test error handling for invalid date range"""
        with pytest.raises(ValueError):
            fmp_model.get_historical_data(
                ticker=SINGLE_SYMBOL,
                api_key=API_KEY,
                start="2023-12-31",
                end="2023-01-01",
            )

    def test_get_historical_data_multiple_symbols(self):
        """Test getting historical data for multiple symbols"""
        results = []
        for symbol in TEST_SYMBOLS:
            result = fmp_model.get_historical_data(
                ticker=symbol,
                api_key=API_KEY,
                start="2023-01-01",
                end="2023-06-30",
            )
            results.append(result)

        assert all(isinstance(r, pd.DataFrame) for r in results)
        assert all(not r.empty for r in results)


@pytest.mark.skip(reason="Intraday tests disabled")
class TestGetIntradayData:
    """Test the get_intraday_data function"""

    def test_get_intraday_data_1hour(self):
        """Test getting 1-hour intraday data"""
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d")

        result = fmp_model.get_intraday_data(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
            start=start_date,
            end=end_date,
            interval="1hour",
        )

        assert isinstance(result, pd.DataFrame)
        # Result might be empty if called outside market hours

    def test_get_intraday_data_intervals(self):
        """Test different intraday intervals"""
        intervals = ["1min", "5min", "15min", "30min", "1hour", "4hour"]
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

        for interval in intervals:
            result = fmp_model.get_intraday_data(
                ticker=SINGLE_SYMBOL,
                api_key=API_KEY,
                start=start_date,
                end=end_date,
                interval=interval,
            )
            assert isinstance(result, pd.DataFrame)

    def test_get_intraday_data_invalid_interval(self):
        """Test error handling for invalid interval"""
        with pytest.raises(ValueError, match="Interval .* is not valid"):
            fmp_model.get_intraday_data(
                ticker=SINGLE_SYMBOL,
                api_key=API_KEY,
                interval="invalid",
            )

    def test_get_intraday_data_default_dates(self):
        """Test getting intraday data with default date range"""
        result = fmp_model.get_intraday_data(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
            interval="1hour",
        )

        assert isinstance(result, pd.DataFrame)


class TestGetHistoricalStatistics:
    """Test the get_historical_statistics function"""

    def test_get_historical_statistics_single_ticker(self):
        """Test getting historical statistics for a single ticker"""
        result = fmp_model.get_historical_statistics(
            ticker=SINGLE_SYMBOL,
            api_key=API_KEY,
        )

        assert isinstance(result, pd.Series)
        assert "Currency" in result.index
        assert "Symbol" in result.index
        assert "Exchange Name" in result.index

    def test_get_historical_statistics_multiple_tickers(self):
        """Test getting historical statistics for multiple tickers"""
        for ticker in TEST_SYMBOLS:
            result = fmp_model.get_historical_statistics(
                ticker=ticker,
                api_key=API_KEY,
            )
            assert isinstance(result, pd.Series)


class TestGetRevenueSegmentation:
    """Test the get_revenue_segmentation function"""

    def test_get_revenue_segmentation_geographic(self):
        """Test getting geographic revenue segmentation"""
        result, no_data = fmp_model.get_revenue_segmentation(
            tickers=SINGLE_SYMBOL,
            method="geographic",
            api_key=API_KEY,
            quarter=False,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_revenue_segmentation_product(self):
        """Test getting product revenue segmentation"""
        result, no_data = fmp_model.get_revenue_segmentation(
            tickers=SINGLE_SYMBOL,
            method="product",
            api_key=API_KEY,
            quarter=False,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_revenue_segmentation_multiple_tickers(self):
        """Test getting revenue segmentation for multiple tickers"""
        result, no_data = fmp_model.get_revenue_segmentation(
            tickers=TEST_SYMBOLS,
            method="geographic",
            api_key=API_KEY,
            quarter=False,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_revenue_segmentation_quarterly(self):
        """Test getting quarterly revenue segmentation"""
        result, no_data = fmp_model.get_revenue_segmentation(
            tickers=SINGLE_SYMBOL,
            method="geographic",
            api_key=API_KEY,
            quarter=True,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_revenue_segmentation_invalid_method(self):
        """Test error handling for invalid method"""
        with pytest.raises(ValueError):
            fmp_model.get_revenue_segmentation(
                tickers=SINGLE_SYMBOL,
                method="invalid",
                api_key=API_KEY,
            )


class TestGetAnalystEstimates:
    """Test the get_analyst_estimates function"""

    def test_get_analyst_estimates_annual(self):
        """Test getting annual analyst estimates"""
        result, no_data = fmp_model.get_analyst_estimates(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            quarter=False,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_analyst_estimates_quarterly(self):
        """Test getting quarterly analyst estimates"""
        result, no_data = fmp_model.get_analyst_estimates(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            quarter=True,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_analyst_estimates_multiple_tickers(self):
        """Test getting analyst estimates for multiple tickers"""
        result, no_data = fmp_model.get_analyst_estimates(
            tickers=TEST_SYMBOLS,
            api_key=API_KEY,
            quarter=False,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_analyst_estimates_with_date_filter(self):
        """Test getting analyst estimates with date filter"""
        result, no_data = fmp_model.get_analyst_estimates(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            quarter=False,
            start_date="2023",
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)


class TestGetProfile:
    """Test the get_profile function"""

    def test_get_profile_single_ticker(self):
        """Test getting profile for a single ticker"""
        result, no_data = fmp_model.get_profile(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert not result.empty
        assert isinstance(no_data, list)
        assert "Symbol" in result.index
        assert "Company Name" in result.index
        assert "Sector" in result.index

    def test_get_profile_multiple_tickers(self):
        """Test getting profile for multiple tickers"""
        result, no_data = fmp_model.get_profile(
            tickers=TEST_SYMBOLS,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert not result.empty
        assert result.shape[1] == len(TEST_SYMBOLS)

    def test_get_profile_as_list(self):
        """Test getting profile with tickers as list"""
        result, no_data = fmp_model.get_profile(
            tickers=TEST_SYMBOLS,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_profile_invalid_ticker_type(self):
        """Test error handling for invalid ticker type"""
        with pytest.raises(ValueError, match="Type for the tickers"):
            fmp_model.get_profile(
                tickers=123,  # Invalid type
                api_key=API_KEY,
            )


class TestGetQuote:
    """Test the get_quote function"""

    def test_get_quote_single_ticker(self):
        """Test getting quote for a single ticker"""
        result, no_data = fmp_model.get_quote(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert not result.empty
        assert isinstance(no_data, list)
        assert "Symbol" in result.index
        assert "Price" in result.index

    def test_get_quote_multiple_tickers(self):
        """Test getting quote for multiple tickers"""
        result, no_data = fmp_model.get_quote(
            tickers=TEST_SYMBOLS,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert not result.empty
        assert result.shape[1] == len(TEST_SYMBOLS)

    def test_get_quote_data_validity(self):
        """Test that quote data has valid values"""
        result, no_data = fmp_model.get_quote(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert not result.empty
        # Price should be a positive number
        assert result.loc["Price", SINGLE_SYMBOL] > 0


class TestGetRating:
    """Test the get_rating function"""

    def test_get_rating_single_ticker(self):
        """Test getting rating for a single ticker"""
        result, no_data = fmp_model.get_rating(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_rating_multiple_tickers(self):
        """Test getting rating for multiple tickers"""
        result, no_data = fmp_model.get_rating(
            tickers=TEST_SYMBOLS,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_rating_columns(self):
        """Test that rating has expected columns"""
        result, no_data = fmp_model.get_rating(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )

        if not result.empty:
            expected_columns = [
                "Rating",
                "Rating Score",
                "DCF Score",
                "ROE Score",
                "ROA Score",
            ]
            for col in expected_columns:
                assert col in result.columns


class TestGetEarningsCalendar:
    """Test the get_earnings_calendar function"""

    def test_get_earnings_calendar_single_ticker(self):
        """Test getting earnings calendar for a single ticker"""
        result, no_data = fmp_model.get_earnings_calendar(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_earnings_calendar_multiple_tickers(self):
        """Test getting earnings calendar for multiple tickers"""
        result, no_data = fmp_model.get_earnings_calendar(
            tickers=TEST_SYMBOLS,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_earnings_calendar_with_dates(self):
        """Test getting earnings calendar with date range"""
        result, no_data = fmp_model.get_earnings_calendar(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            start_date="2023-01-01",
            end_date="2023-12-31",
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_earnings_calendar_actual_dates(self):
        """Test getting earnings calendar with actual dates"""
        result, no_data = fmp_model.get_earnings_calendar(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            actual_dates=True,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_earnings_calendar_quarterly(self):
        """Test getting earnings calendar with quarterly periods"""
        result, no_data = fmp_model.get_earnings_calendar(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            actual_dates=False,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)


class TestGetDividendCalendar:
    """Test the get_dividend_calendar function"""

    def test_get_dividend_calendar_single_ticker(self):
        """Test getting dividend calendar for a single ticker"""
        result, no_data = fmp_model.get_dividend_calendar(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_dividend_calendar_multiple_tickers(self):
        """Test getting dividend calendar for multiple tickers"""
        result, no_data = fmp_model.get_dividend_calendar(
            tickers=TEST_SYMBOLS,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_dividend_calendar_with_dates(self):
        """Test getting dividend calendar with date range"""
        result, no_data = fmp_model.get_dividend_calendar(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            start_date="2023-01-01",
            end_date="2023-12-31",
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_dividend_calendar_columns(self):
        """Test that dividend calendar has expected columns"""
        result, no_data = fmp_model.get_dividend_calendar(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )

        if not result.empty:
            expected_columns = [
                "Adj Dividend",
                "Dividend",
                "Yield",
                "Record Date",
                "Payment Date",
            ]
            for col in expected_columns:
                assert col in result.columns


@pytest.mark.skip(reason="ESG tests disabled")
class TestGetESGScores:
    """Test the get_esg_scores function"""

    def test_get_esg_scores_single_ticker(self):
        """Test getting ESG scores for a single ticker"""
        result, no_data = fmp_model.get_esg_scores(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)
        assert isinstance(no_data, list)

    def test_get_esg_scores_multiple_tickers(self):
        """Test getting ESG scores for multiple tickers"""
        result, no_data = fmp_model.get_esg_scores(
            tickers=TEST_SYMBOLS,
            api_key=API_KEY,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_esg_scores_annual(self):
        """Test getting annual ESG scores"""
        result, no_data = fmp_model.get_esg_scores(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            quarter=False,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_esg_scores_quarterly(self):
        """Test getting quarterly ESG scores"""
        result, no_data = fmp_model.get_esg_scores(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            quarter=True,
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_esg_scores_with_dates(self):
        """Test getting ESG scores with date range"""
        result, no_data = fmp_model.get_esg_scores(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            start_date="2022-01-01",
            end_date="2023-12-31",
            progress_bar=False,
        )

        assert isinstance(result, pd.DataFrame)

    def test_get_esg_scores_columns(self):
        """Test that ESG scores have expected columns"""
        result, no_data = fmp_model.get_esg_scores(
            tickers=SINGLE_SYMBOL,
            api_key=API_KEY,
            progress_bar=False,
        )

        if not result.empty:
            expected_columns = [
                "Environmental Score",
                "Social Score",
                "Governance Score",
                "ESG Score",
            ]
            # Check if any of the expected columns are present
            assert any(col in result.columns for col in expected_columns)


# Integration tests combining multiple functions
class TestIntegration:
    """Integration tests that use multiple functions together"""

    def test_comprehensive_data_retrieval(self):
        """Test retrieving multiple data types for a single ticker"""
        ticker = SINGLE_SYMBOL

        # Get profile
        profile, _ = fmp_model.get_profile(
            tickers=ticker, api_key=API_KEY, progress_bar=False
        )
        assert not profile.empty

        # Get quote
        quote, _ = fmp_model.get_quote(
            tickers=ticker, api_key=API_KEY, progress_bar=False
        )
        assert not quote.empty

        # Get historical data
        historical = fmp_model.get_historical_data(
            ticker=ticker,
            api_key=API_KEY,
            start="2023-01-01",
            end="2023-12-31",
        )
        assert not historical.empty

        # Get financial statement
        income = fmp_model.get_financial_statement(
            ticker=ticker, statement="income", api_key=API_KEY, quarter=False
        )
        assert not income.empty

    def test_multiple_tickers_workflow(self):
        """Test workflow with multiple tickers"""
        # Get profiles for all test symbols
        profiles, no_data = fmp_model.get_profile(
            tickers=TEST_SYMBOLS, api_key=API_KEY, progress_bar=False
        )

        assert not profiles.empty
        assert profiles.shape[1] >= len(TEST_SYMBOLS) - len(no_data)

        # Get quotes for all test symbols
        quotes, no_data = fmp_model.get_quote(
            tickers=TEST_SYMBOLS, api_key=API_KEY, progress_bar=False
        )

        assert not quotes.empty
        assert quotes.shape[1] >= len(TEST_SYMBOLS) - len(no_data)

    def test_time_series_consistency(self):
        """Test that time series data is consistent"""
        ticker = SINGLE_SYMBOL
        start = "2023-01-01"
        end = "2023-06-30"

        # Get historical data
        historical = fmp_model.get_historical_data(
            ticker=ticker, api_key=API_KEY, start=start, end=end
        )

        if not historical.empty:
            # Check that dates are sorted
            assert historical.index.is_monotonic_increasing or historical.index.is_monotonic_decreasing

            # Check that all required columns are present
            assert "Open" in historical.columns
            assert "Close" in historical.columns
