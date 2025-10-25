#!/usr/bin/env python3
"""
Company Profile Refetching Tool

This tool refetches company profile data from FMP API and updates the cache.
It can be run to:
1. Update all companies with missing profile fields
2. Refresh all company profiles
3. Update specific symbols
4. Detect and fix incomplete profiles

Usage:
    python tools/refetch_company_profiles.py --mode missing
    python tools/refetch_company_profiles.py --mode all --batch-size 50
    python tools/refetch_company_profiles.py --symbols AAPL,MSFT,GOOGL
    python tools/refetch_company_profiles.py --dry-run --mode missing
"""

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List, Set, Tuple

import mysql.connector
import pandas as pd
from dotenv import load_dotenv
from tqdm import tqdm

# Add the project root to the path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from financetoolkit import fmp_model
from financetoolkit.fmp_cache_writer import get_cache_writer
from financetoolkit.utilities import logger_model

logger = logger_model.get_logger()


class ProfileRefetcher:
    """Tool for refetching and updating company profile data."""
    
    def __init__(self, api_key: str, db_config: dict, rate_limit: float = 0.12):
        """
        Initialize the profile refetcher.
        
        Args:
            api_key (str): FMP API key
            db_config (dict): Database configuration
            rate_limit (float): Seconds to wait between API calls
        """
        self.api_key = api_key
        self.db_config = db_config
        self.rate_limit = rate_limit
        self.cache_writer = get_cache_writer()
        
        # Essential fields that should be populated for a complete profile
        self.essential_fields = [
            'company_name', 'exchange', 'sector', 'industry', 'country',
            'description', 'website', 'ceo', 'mkt_cap', 'price'
        ]
    
    def get_database_connection(self):
        """Get database connection."""
        return mysql.connector.connect(**self.db_config)
    
    def get_all_symbols(self) -> List[str]:
        """Get all symbols from company_profile table."""
        conn = self.get_database_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT symbol FROM company_profile ORDER BY symbol")
            symbols = [row[0] for row in cursor.fetchall()]
            return symbols
        finally:
            cursor.close()
            conn.close()
    
    def get_incomplete_profiles(self) -> List[Tuple[str, List[str]]]:
        """
        Get symbols with incomplete profiles and their missing fields.
        
        Returns:
            List of tuples (symbol, missing_fields)
        """
        conn = self.get_database_connection()
        cursor = conn.cursor(dictionary=True)
        
        incomplete_profiles = []
        
        try:
            # Get all profiles
            cursor.execute("SELECT * FROM company_profile")
            profiles = cursor.fetchall()
            
            for profile in profiles:
                missing_fields = []
                for field in self.essential_fields:
                    if profile.get(field) is None or profile.get(field) == '':
                        missing_fields.append(field)
                
                if missing_fields:
                    incomplete_profiles.append((profile['symbol'], missing_fields))
            
            return incomplete_profiles
            
        finally:
            cursor.close()
            conn.close()
    
    def analyze_profile_completeness(self) -> dict:
        """
        Analyze the completeness of all profiles in the database.
        
        Returns:
            Dict with analysis results
        """
        conn = self.get_database_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute("SELECT COUNT(*) as total FROM company_profile")
            total_profiles = cursor.fetchone()['total']
            
            # Check completeness for each essential field
            field_stats = {}
            for field in self.essential_fields:
                cursor.execute(
                    f"SELECT COUNT(*) as populated FROM company_profile WHERE {field} IS NOT NULL AND {field} != ''"
                )
                populated = cursor.fetchone()['populated']
                field_stats[field] = {
                    'populated': populated,
                    'missing': total_profiles - populated,
                    'percentage': (populated / total_profiles * 100) if total_profiles > 0 else 0
                }
            
            # Count profiles that are missing any essential field
            conditions = [f"{field} IS NULL OR {field} = ''" for field in self.essential_fields]
            where_clause = " OR ".join(conditions)
            cursor.execute(f"SELECT COUNT(*) as incomplete FROM company_profile WHERE {where_clause}")
            incomplete_count = cursor.fetchone()['incomplete']
            
            return {
                'total_profiles': total_profiles,
                'complete_profiles': total_profiles - incomplete_count,
                'incomplete_profiles': incomplete_count,
                'completion_rate': ((total_profiles - incomplete_count) / total_profiles * 100) if total_profiles > 0 else 0,
                'field_stats': field_stats
            }
            
        finally:
            cursor.close()
            conn.close()
    
    def refetch_profile(self, symbol: str, dry_run: bool = False) -> Tuple[bool, str]:
        """
        Refetch profile for a single symbol.
        
        Args:
            symbol (str): Stock symbol
            dry_run (bool): If True, don't actually update the database
            
        Returns:
            Tuple of (success, message)
        """
        try:
            # Fetch profile from API
            logger.debug(f"Fetching profile for {symbol} from FMP API")
            profile_df, no_data = fmp_model._get_profile_api(
                tickers=symbol,
                api_key=self.api_key,
                progress_bar=False,
                user_subscription="Free"
            )
            
            if no_data or profile_df.empty:
                return False, f"No data returned from API for {symbol}"
            
            if symbol not in profile_df.columns:
                return False, f"Symbol {symbol} not found in API response"
            
            profile_series = profile_df[symbol]
            
            if dry_run:
                return True, f"Would update profile for {symbol} (dry run)"
            
            # Write to cache
            success = self.cache_writer.write_company_profile(symbol, profile_series)
            
            if success:
                return True, f"Successfully updated profile for {symbol}"
            else:
                return False, f"Failed to write profile to cache for {symbol}"
                
        except Exception as e:
            return False, f"Error fetching profile for {symbol}: {str(e)}"
    
    def refetch_batch(self, symbols: List[str], dry_run: bool = False) -> dict:
        """
        Refetch profiles for a batch of symbols.
        
        Args:
            symbols (List[str]): List of symbols to refetch
            dry_run (bool): If True, don't actually update the database
            
        Returns:
            Dict with results summary
        """
        results = {
            'total': len(symbols),
            'successful': 0,
            'failed': 0,
            'errors': []
        }
        
        progress_bar = tqdm(symbols, desc="Refetching profiles")
        
        for symbol in progress_bar:
            progress_bar.set_postfix_str(f"Processing {symbol}")
            
            success, message = self.refetch_profile(symbol, dry_run)
            
            if success:
                results['successful'] += 1
                logger.info(message)
            else:
                results['failed'] += 1
                results['errors'].append(f"{symbol}: {message}")
                logger.error(message)
            
            # Rate limiting
            if self.rate_limit > 0:
                time.sleep(self.rate_limit)
        
        return results
    
    def refetch_missing(self, dry_run: bool = False) -> dict:
        """
        Refetch profiles for all symbols with missing essential fields.
        
        Args:
            dry_run (bool): If True, don't actually update the database
            
        Returns:
            Dict with results summary
        """
        logger.info("Analyzing profile completeness...")
        incomplete_profiles = self.get_incomplete_profiles()
        
        if not incomplete_profiles:
            logger.info("No incomplete profiles found!")
            return {'total': 0, 'successful': 0, 'failed': 0, 'errors': []}
        
        symbols_to_refetch = [symbol for symbol, _ in incomplete_profiles]
        
        logger.info(f"Found {len(symbols_to_refetch)} profiles with missing data")
        for symbol, missing_fields in incomplete_profiles[:10]:  # Show first 10
            logger.info(f"  {symbol}: missing {', '.join(missing_fields)}")
        
        if len(incomplete_profiles) > 10:
            logger.info(f"  ... and {len(incomplete_profiles) - 10} more")
        
        return self.refetch_batch(symbols_to_refetch, dry_run)
    
    def refetch_all(self, batch_size: int = 50, dry_run: bool = False) -> dict:
        """
        Refetch all profiles in the database.
        
        Args:
            batch_size (int): Number of symbols to process in each batch
            dry_run (bool): If True, don't actually update the database
            
        Returns:
            Dict with results summary
        """
        symbols = self.get_all_symbols()
        logger.info(f"Refetching all {len(symbols)} profiles")
        
        # Process in batches to avoid overwhelming the API
        all_results = {
            'total': len(symbols),
            'successful': 0,
            'failed': 0,
            'errors': []
        }
        
        for i in range(0, len(symbols), batch_size):
            batch = symbols[i:i+batch_size]
            logger.info(f"Processing batch {i//batch_size + 1} ({len(batch)} symbols)")
            
            batch_results = self.refetch_batch(batch, dry_run)
            
            all_results['successful'] += batch_results['successful']
            all_results['failed'] += batch_results['failed']
            all_results['errors'].extend(batch_results['errors'])
            
            # Longer pause between batches
            if i + batch_size < len(symbols):
                logger.info("Pausing between batches...")
                time.sleep(2.0)
        
        return all_results
    
    def print_analysis(self):
        """Print detailed analysis of profile completeness."""
        analysis = self.analyze_profile_completeness()
        
        print("\n" + "="*60)
        print("COMPANY PROFILE COMPLETENESS ANALYSIS")
        print("="*60)
        
        print(f"Total Profiles: {analysis['total_profiles']}")
        print(f"Complete Profiles: {analysis['complete_profiles']}")
        print(f"Incomplete Profiles: {analysis['incomplete_profiles']}")
        print(f"Overall Completion Rate: {analysis['completion_rate']:.1f}%")
        
        print("\nField-by-Field Analysis:")
        print("-" * 60)
        for field, stats in analysis['field_stats'].items():
            print(f"{field:20} | {stats['populated']:>6} populated | {stats['missing']:>6} missing | {stats['percentage']:>5.1f}%")
        
        print("\n" + "="*60)


def load_config():
    """Load configuration from environment variables."""
    # Try to load from .env file
    env_path = Path.cwd()
    while env_path != env_path.parent:
        env_file = env_path / ".env"
        if env_file.exists():
            load_dotenv(env_file)
            break
        env_path = env_path.parent
    
    api_key = os.getenv("FMP_API_KEY")
    if not api_key:
        raise ValueError("FMP_API_KEY not found in environment variables")
    
    db_config = {
        "host": os.getenv("DB_HOST", "localhost"),
        "user": os.getenv("DB_USER", "fmp_user"),
        "password": os.getenv("DB_PASSWORD", "fmp_password"),
        "database": os.getenv("DB_NAME", "fmp_cache"),
        "port": int(os.getenv("DB_PORT", "3306")),
    }
    
    return api_key, db_config


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Refetch company profile data from FMP API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Analyze current completeness
  python tools/refetch_company_profiles.py --analyze
  
  # Refetch only profiles with missing essential fields
  python tools/refetch_company_profiles.py --mode missing
  
  # Refetch all profiles (use with caution)
  python tools/refetch_company_profiles.py --mode all --batch-size 25
  
  # Refetch specific symbols
  python tools/refetch_company_profiles.py --symbols AAPL,MSFT,GOOGL
  
  # Dry run to see what would be updated
  python tools/refetch_company_profiles.py --mode missing --dry-run
        """
    )
    
    parser.add_argument(
        "--mode",
        choices=["missing", "all"],
        help="Refetch mode: 'missing' for incomplete profiles, 'all' for everything"
    )
    
    parser.add_argument(
        "--symbols",
        help="Comma-separated list of specific symbols to refetch"
    )
    
    parser.add_argument(
        "--batch-size",
        type=int,
        default=50,
        help="Batch size for processing (default: 50)"
    )
    
    parser.add_argument(
        "--rate-limit",
        type=float,
        default=0.12,
        help="Seconds to wait between API calls (default: 0.12)"
    )
    
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without actually updating the database"
    )
    
    parser.add_argument(
        "--analyze",
        action="store_true",
        help="Only analyze and display profile completeness statistics"
    )
    
    args = parser.parse_args()
    
    # Load configuration
    try:
        api_key, db_config = load_config()
    except Exception as e:
        print(f"Configuration error: {e}")
        return 1
    
    # Initialize refetcher
    refetcher = ProfileRefetcher(api_key, db_config, args.rate_limit)
    
    # Handle analyze mode
    if args.analyze:
        refetcher.print_analysis()
        return 0
    
    # Validate arguments
    if not args.mode and not args.symbols:
        print("Error: Must specify either --mode or --symbols")
        parser.print_help()
        return 1
    
    # Execute the appropriate mode
    try:
        start_time = datetime.now()
        
        if args.symbols:
            symbols = [s.strip().upper() for s in args.symbols.split(",")]
            print(f"Refetching profiles for {len(symbols)} symbols: {', '.join(symbols)}")
            results = refetcher.refetch_batch(symbols, args.dry_run)
            
        elif args.mode == "missing":
            print("Refetching profiles with missing essential fields...")
            results = refetcher.refetch_missing(args.dry_run)
            
        elif args.mode == "all":
            print(f"Refetching ALL profiles (batch size: {args.batch_size})...")
            print("WARNING: This will make many API calls!")
            response = input("Are you sure you want to continue? (yes/no): ")
            if response.lower() != "yes":
                print("Aborted.")
                return 0
            results = refetcher.refetch_all(args.batch_size, args.dry_run)
        
        # Print results
        end_time = datetime.now()
        duration = end_time - start_time
        
        print("\n" + "="*60)
        print("REFETCH RESULTS")
        print("="*60)
        print(f"Total processed: {results['total']}")
        print(f"Successful: {results['successful']}")
        print(f"Failed: {results['failed']}")
        print(f"Duration: {duration}")
        print(f"Success rate: {(results['successful']/results['total']*100):.1f}%" if results['total'] > 0 else "N/A")
        
        if results['errors']:
            print(f"\nErrors ({len(results['errors'])}):")
            for error in results['errors'][:10]:  # Show first 10 errors
                print(f"  {error}")
            if len(results['errors']) > 10:
                print(f"  ... and {len(results['errors']) - 10} more errors")
        
        print("\nDone!")
        return 0 if results['failed'] == 0 else 1
        
    except KeyboardInterrupt:
        print("\nOperation cancelled by user.")
        return 1
    except Exception as e:
        print(f"Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())