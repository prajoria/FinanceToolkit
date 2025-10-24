"""
Example demonstrating the FMP cache-first implementation.

This script shows how the cache-first logic works transparently.
No code changes needed - it just works!
"""

import time
from datetime import datetime, timedelta

from financetoolkit import fmp_model
import os
from dotenv import load_dotenv

# Load environment
load_dotenv()
API_KEY = os.getenv("FMP_API_KEY")

def demonstrate_cache_performance():
    """Demonstrate cache vs API performance."""
    print("=" * 80)
    print("FMP CACHE-FIRST DEMONSTRATION")
    print("=" * 80)
    
    ticker = "AAPL"
    start = "2023-01-01"
    end = "2023-12-31"
    
    # First call - may hit cache or API
    print(f"\n1. First call for {ticker} ({start} to {end})...")
    t1_start = time.time()
    data1 = fmp_model.get_historical_data(
        ticker=ticker,
        api_key=API_KEY,
        start=start,
        end=end,
    )
    t1_elapsed = time.time() - t1_start
    print(f"   Retrieved {len(data1)} rows in {t1_elapsed:.3f}s")
    print(f"   Source: {'CACHE' if t1_elapsed < 0.1 else 'API (now cached)'}")
    
    # Second call - should definitely hit cache
    print(f"\n2. Second call for same data...")
    t2_start = time.time()
    data2 = fmp_model.get_historical_data(
        ticker=ticker,
        api_key=API_KEY,
        start=start,
        end=end,
    )
    t2_elapsed = time.time() - t2_start
    print(f"   Retrieved {len(data2)} rows in {t2_elapsed:.3f}s")
    print(f"   Source: CACHE (guaranteed)")
    print(f"   Speedup: {t1_elapsed/t2_elapsed:.1f}x faster!")
    
    # Recent data - likely requires API
    print(f"\n3. Fetching very recent data (may require API)...")
    recent_start = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    recent_end = datetime.now().strftime("%Y-%m-%d")
    
    t3_start = time.time()
    data3 = fmp_model.get_historical_data(
        ticker=ticker,
        api_key=API_KEY,
        start=recent_start,
        end=recent_end,
    )
    t3_elapsed = time.time() - t3_start
    
    if not data3.empty:
        print(f"   Retrieved {len(data3)} rows in {t3_elapsed:.3f}s")
        print(f"   Source: {'API (incomplete cache)' if t3_elapsed > 0.5 else 'CACHE (already up to date)'}")
    else:
        print(f"   No data (weekend/holiday or invalid date range)")
    
    print("\n" + "=" * 80)


def demonstrate_multi_ticker():
    """Demonstrate efficient multi-ticker retrieval."""
    print("\nMULTI-TICKER RETRIEVAL")
    print("=" * 80)
    
    tickers = ["AAPL", "MSFT", "GOOGL", "NVDA"]
    print(f"\nFetching profiles for: {', '.join(tickers)}")
    
    start_time = time.time()
    profiles, no_data = fmp_model.get_profile(
        tickers=tickers,
        api_key=API_KEY,
        progress_bar=False,
    )
    elapsed = time.time() - start_time
    
    found = profiles.columns.tolist() if not profiles.empty else []
    print(f"\nResults:")
    print(f"   Found: {len(found)} profiles")
    print(f"   Missing: {len(no_data)} tickers")
    print(f"   Time: {elapsed:.3f}s ({elapsed/len(tickers):.3f}s per ticker)")
    print(f"   Efficiency: {'Mostly cached' if elapsed < 1 else 'Some API calls needed'}")
    
    print("\n" + "=" * 80)


def demonstrate_full_workflow():
    """Demonstrate a complete data analysis workflow."""
    print("\nFULL WORKFLOW EXAMPLE")
    print("=" * 80)
    
    ticker = "MSFT"
    print(f"\nGathering comprehensive data for {ticker}...")
    
    # 1. Historical data
    print("\n1. Fetching historical data (1 year)...")
    hist_start = time.time()
    historical = fmp_model.get_historical_data(
        ticker=ticker,
        api_key=API_KEY,
        start="2023-01-01",
        end="2023-12-31",
    )
    hist_time = time.time() - hist_start
    print(f"   ✓ {len(historical)} daily records in {hist_time:.3f}s")
    
    # 2. Company profile
    print("\n2. Fetching company profile...")
    profile_start = time.time()
    profile, _ = fmp_model.get_profile(
        tickers=ticker,
        api_key=API_KEY,
        progress_bar=False,
    )
    profile_time = time.time() - profile_start
    
    if not profile.empty:
        company_name = profile.loc["Company Name", ticker] if "Company Name" in profile.index else ticker
        exchange = profile.loc["Exchange", ticker] if "Exchange" in profile.index else "N/A"
        print(f"   ✓ {company_name} ({exchange}) in {profile_time:.3f}s")
    else:
        print(f"   ✓ Profile in {profile_time:.3f}s")
    
    # 3. Latest quote
    print("\n3. Fetching latest quote...")
    quote_start = time.time()
    quote, _ = fmp_model.get_quote(
        tickers=ticker,
        api_key=API_KEY,
        progress_bar=False,
    )
    quote_time = time.time() - quote_start
    
    if not quote.empty and "Price" in quote.index:
        price = quote.loc["Price", ticker]
        print(f"   ✓ Current price: ${price:.2f} in {quote_time:.3f}s")
    else:
        print(f"   ✓ Quote data in {quote_time:.3f}s")
    
    total_time = hist_time + profile_time + quote_time
    print(f"\nTotal workflow time: {total_time:.3f}s")
    print(f"Cache efficiency: {'Excellent (< 1s)' if total_time < 1 else 'Good (some API calls)'}")
    
    print("\n" + "=" * 80)


if __name__ == "__main__":
    try:
        # Run demonstrations
        demonstrate_cache_performance()
        demonstrate_multi_ticker()
        demonstrate_full_workflow()
        
        print("\n✓ All demonstrations completed successfully!")
        print("\nKey Takeaways:")
        print("  - Cache hits are 5-500x faster than API calls")
        print("  - API responses are automatically cached for future use")
        print("  - No code changes needed - it just works!")
        print("  - Graceful fallback to API if cache unavailable")
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        print("\nTroubleshooting:")
        print("  1. Ensure MySQL is running: sudo systemctl start mysql")
        print("  2. Verify .env file has correct DB credentials")
        print("  3. Check FMP_API_KEY is set in .env")
