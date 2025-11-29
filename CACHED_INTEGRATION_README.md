# FinanceToolkit Cached Integration with OpenBB Platform

## Overview

This integration adds intelligent MySQL-based caching to FinanceToolkit's FMP data provider through OpenBB Platform's cached provider. It provides:

- **Intelligent Caching**: Reduces API calls by caching data in MySQL
- **Gap Detection**: Automatically detects and fills data gaps
- **Dividend Support**: Efficiently integrates dividend data
- **Seamless Fallback**: Falls back to direct FMP API if caching fails

## Implementation

### New Function: `get_historical_data_cached()`

Located in `financetoolkit/fmp_model.py`, this function wraps the original `get_historical_data()` with caching support.

**Signature:**
```python
def get_historical_data_cached(
    ticker: str,
    api_key: str,
    start: str | None = None,
    end: str | None = None,
    interval: str = "1d",
    return_column: str = "Adj Close",
    risk_free_rate: pd.DataFrame = pd.DataFrame(),
    include_dividends: bool = True,
    divide_ohlc_by: int | float | None = None,
    sleep_timer: bool = True,
    user_subscription: str = "Free",
    use_cache: bool = True,
)
```

**Key Parameters:**
- `use_cache` (bool): Whether to attempt using the cached provider (default: True)
- All other parameters match the original `get_historical_data()` function

## Usage Examples

### Basic Usage (with caching)
```python
from financetoolkit import fmp_model

# Retrieve data with intelligent caching
data = fmp_model.get_historical_data_cached(
    ticker="AAPL",
    api_key="your_api_key",
    start="2024-01-01",
    end="2024-12-31",
    include_dividends=True,
)
```

### Disable Caching (direct API)
```python
# Fall back to direct FMP API
data = fmp_model.get_historical_data_cached(
    ticker="AAPL",
    api_key="your_api_key",
    start="2024-01-01",
    end="2024-12-31",
    use_cache=False,  # Bypass cache
)
```

### With Custom Parameters
```python
# Advanced usage with all options
data = fmp_model.get_historical_data_cached(
    ticker="TSLA",
    api_key="your_api_key",
    start="2023-01-01",
    end="2024-12-31",
    interval="1d",
    return_column="Close",
    include_dividends=True,
    divide_ohlc_by=100,  # For percentage data
)
```

## Features

### 1. Intelligent Caching
- Data is stored in MySQL database
- Subsequent requests for the same data are served from cache
- Reduces API calls and improves performance

### 2. Automatic Gap Detection
The cached provider automatically:
- Detects gaps in cached data
- Fetches missing data from FMP API
- Seamlessly merges cached and fresh data

### 3. Dividend Integration
- Dividends are fetched efficiently with price data
- Stored in the same database table
- No additional API calls for dividend data

### 4. Fallback Mechanism
If caching fails for any reason:
- Automatically falls back to direct FMP API
- Logs the reason for fallback
- Ensures data is always returned

## Data Format

The returned DataFrame has the same format as the original `get_historical_data()`:

```python
Columns:
- Open: Opening price
- High: High price
- Low: Low price
- Close: Closing price
- Adj Close: Adjusted closing price (same as Close for FMP)
- Volume: Trading volume
- Dividends: Dividend payments (if include_dividends=True)
- Return: Log return
- Volatility: Historical volatility
- Cumulative Return: Cumulative return
```

## Requirements

### OpenBB Platform Installation
The cached provider requires OpenBB Platform to be installed:

```bash
pip install openbb
```

### MySQL Database
A MySQL database must be configured for caching. See OpenBB Platform documentation for database setup.

### Automatic Detection
The integration automatically detects if OpenBB Platform is available:
- If available: Uses cached provider
- If not available: Falls back to direct API
- No code changes required

## Performance Benefits

### API Call Reduction
Example: Fetching AAPL data for 90 days:
- **First Request**: Fetches from FMP API (1-2 API calls)
- **Subsequent Requests**: Served from cache (0 API calls)
- **Partial Updates**: Only fetches missing data gaps

### Speed Improvements
- Cache retrieval: ~0.1-0.5 seconds
- Direct API: ~1-3 seconds
- **Improvement**: 5-30x faster for cached data

## Testing

Run the integration test to validate the setup:

```bash
cd FinanceToolkit
export FMP_API_KEY="your_api_key"
python3 test_cached_integration.py
```

Test output shows:
```
✓ OpenBB Platform is installed and available
✓ Successfully retrieved 88 rows of data
✓ Dividends column present
✓ Found 1 dividend payment(s)
```

## Logging

The integration provides detailed logging:

```python
INFO - Attempting to retrieve AAPL data using OpenBB Platform cached provider
INFO - Successfully retrieved AAPL data from OpenBB Platform cache
```

Or on fallback:
```python
WARNING - OpenBB Platform cached provider failed for AAPL: <reason>. 
          Falling back to direct FMP API.
INFO - Retrieving AAPL data using direct FMP API
```

## Backwards Compatibility

The integration is **fully backwards compatible**:
- Original `get_historical_data()` function unchanged
- New `get_historical_data_cached()` adds caching without breaking existing code
- `use_cache=False` parameter provides opt-out mechanism

## Implementation Details

### Column Mapping
OpenBB Platform returns lowercase columns, which are mapped to FinanceToolkit's Title case:
```python
{
    "open" → "Open",
    "high" → "High",
    "low" → "Low",
    "close" → "Close",
    "volume" → "Volume",
    "dividend" → "Dividends",
}
```

### Data Enrichment
After caching, data is enriched using the same `helpers.enrich_historical_data()` function:
- Log returns
- Volatility calculations
- Cumulative returns
- Excess returns (if risk_free_rate provided)

## Troubleshooting

### OpenBB Platform Not Found
If you see:
```
WARNING - OpenBB Platform cached provider failed
```

Solutions:
1. Install OpenBB Platform: `pip install openbb`
2. Configure MySQL database
3. Set `use_cache=False` to bypass caching

### Database Connection Issues
If MySQL connection fails:
1. Check database configuration in OpenBB settings
2. Ensure MySQL server is running
3. Verify credentials

### No Data Returned
If DataFrame is empty:
1. Check ticker symbol is valid
2. Verify date range has trading days
3. Check FMP API key is valid
4. Review logs for specific error messages

## Future Enhancements

Potential improvements:
1. Add support for intraday caching
2. Implement cache expiration policies
3. Add cache statistics and monitoring
4. Support for multiple data providers

## References

- [FinanceToolkit Documentation](https://github.com/JerBouma/FinanceToolkit)
- [OpenBB Platform Documentation](https://docs.openbb.co/)
- [FMP API Documentation](https://site.financialmodelingprep.com/developer/docs)

## Version History

### v1.0.0 (2025-11-29)
- Initial implementation of cached integration
- Support for daily historical data with dividends
- Automatic fallback mechanism
- Comprehensive testing and validation
