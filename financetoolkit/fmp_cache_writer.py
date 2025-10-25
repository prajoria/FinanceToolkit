"""FMP Cache Writer - Writes API responses to MySQL database"""

__docformat__ = "google"

import os
from datetime import datetime
from pathlib import Path

import mysql.connector
import pandas as pd

from financetoolkit.utilities import logger_model

logger = logger_model.get_logger()


class FMPCacheWriter:
    """
    Writes FMP API responses to MySQL database for caching.
    """

    def __init__(
        self,
        host: str = "localhost",
        user: str = "root",
        password: str = "",
        database: str = "fmp_cache",
        port: int = 3306,
    ):
        """
        Initialize the cache writer with database connection parameters.

        Args:
            host (str): Database host. Defaults to "localhost".
            user (str): Database user. Defaults to "root".
            password (str): Database password. Defaults to "".
            database (str): Database name. Defaults to "fmp_cache".
            port (int): Database port. Defaults to 3306.
        """
        self.connection_params = {
            "host": host,
            "user": user,
            "password": password,
            "database": database,
            "port": port,
        }
        self._connection = None

    def _get_connection(self):
        """Get or create database connection."""
        if self._connection is None or not self._connection.is_connected():
            self._connection = mysql.connector.connect(**self.connection_params)
        return self._connection

    def _close_connection(self):
        """Close database connection."""
        if self._connection is not None and self._connection.is_connected():
            self._connection.close()
            self._connection = None

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self._close_connection()

    def write_historical_data(
        self, ticker: str, historical_data: pd.DataFrame
    ) -> bool:
        """
        Write historical price data to cache.

        Args:
            ticker (str): The ticker symbol.
            historical_data (pd.DataFrame): DataFrame with OHLC data indexed by date.

        Returns:
            bool: True if successful, False otherwise.
        """
        if historical_data.empty:
            logger.debug(f"No historical data to cache for {ticker}")
            return False

        try:
            conn = self._get_connection()
            cursor = conn.cursor()

            # Prepare data for insertion
            data_to_insert = []
            for date_index, row in historical_data.iterrows():
                # Convert Period to datetime if needed
                if hasattr(date_index, 'to_timestamp'):
                    date_str = date_index.to_timestamp().strftime('%Y-%m-%d')
                else:
                    date_str = pd.to_datetime(date_index).strftime('%Y-%m-%d')

                data_to_insert.append(
                    (
                        ticker,
                        date_str,
                        float(row.get("Open", 0)) if pd.notna(row.get("Open")) else None,
                        float(row.get("High", 0)) if pd.notna(row.get("High")) else None,
                        float(row.get("Low", 0)) if pd.notna(row.get("Low")) else None,
                        float(row.get("Close", 0)) if pd.notna(row.get("Close")) else None,
                        float(row.get("Adj Close", 0)) if pd.notna(row.get("Adj Close")) else None,
                        int(row.get("Volume", 0)) if pd.notna(row.get("Volume")) else None,
                        int(row.get("Volume", 0)) if pd.notna(row.get("Volume")) else None,  # unadjusted_volume
                        float(row.get("Change", 0)) if pd.notna(row.get("Change")) and "Change" in row.index else None,
                        float(row.get("Change %", 0)) if pd.notna(row.get("Change %")) and "Change %" in row.index else None,
                        None,  # vwap
                        None,  # label
                        None,  # change_over_time
                        datetime.now(),
                    )
                )

            if not data_to_insert:
                logger.debug(f"No valid data rows to cache for {ticker}")
                return False

            # Insert or update data
            insert_query = """
                INSERT INTO historical_prices_daily
                (symbol, date, open, high, low, close, adj_close, volume, unadjusted_volume,
                 `change`, change_percent, vwap, label, change_over_time, cached_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    open = VALUES(open),
                    high = VALUES(high),
                    low = VALUES(low),
                    close = VALUES(close),
                    adj_close = VALUES(adj_close),
                    volume = VALUES(volume),
                    unadjusted_volume = VALUES(unadjusted_volume),
                    `change` = VALUES(`change`),
                    change_percent = VALUES(change_percent),
                    vwap = VALUES(vwap),
                    label = VALUES(label),
                    change_over_time = VALUES(change_over_time),
                    cached_at = VALUES(cached_at)
            """

            cursor.executemany(insert_query, data_to_insert)
            conn.commit()

            logger.info(
                f"Successfully cached {len(data_to_insert)} rows of historical data for {ticker}"
            )
            cursor.close()
            return True

        except Exception as e:
            logger.error(f"Error writing historical data to cache for {ticker}: {e}")
            if conn:
                conn.rollback()
            return False

    def write_company_profile(self, ticker: str, profile_data: pd.Series) -> bool:
        """
        Write company profile data to cache in the new company_profile table.

        Args:
            ticker (str): The ticker symbol.
            profile_data (pd.Series): Series with company profile information.

        Returns:
            bool: True if successful, False otherwise.
        """
        if profile_data.empty:
            logger.debug(f"No profile data to cache for {ticker}")
            return False

        try:
            conn = self._get_connection()
            cursor = conn.cursor()

            # Helper function to safely get values with type conversion
            def safe_get(key, default=None, convert_type=None):
                value = profile_data.get(key, default)
                if value is None or pd.isna(value) or value == "":
                    return None
                if convert_type:
                    try:
                        if convert_type == int:
                            # Handle float-to-int conversion
                            return int(float(value))
                        elif convert_type == bool:
                            # Handle string boolean conversion
                            if isinstance(value, str):
                                return value.lower() in ('true', '1', 'yes', 'on')
                            return bool(value)
                        else:
                            return convert_type(value)
                    except (ValueError, TypeError):
                        return None
                return value

            # Prepare data for insertion with complete field mapping
            insert_query = """
                INSERT INTO company_profile
                (symbol, price, beta, vol_avg, mkt_cap, last_div, `range`, changes,
                 company_name, currency, cik, isin, cusip, exchange, exchange_short_name,
                 industry, website, description, ceo, sector, country, full_time_employees,
                 phone, address, city, state, zip, dcf_diff, dcf, ipo_date,
                 image, default_image, is_etf, is_actively_trading, is_adr, is_fund)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    price = VALUES(price),
                    beta = VALUES(beta),
                    vol_avg = VALUES(vol_avg),
                    mkt_cap = VALUES(mkt_cap),
                    last_div = VALUES(last_div),
                    `range` = VALUES(`range`),
                    changes = VALUES(changes),
                    company_name = VALUES(company_name),
                    currency = VALUES(currency),
                    cik = VALUES(cik),
                    isin = VALUES(isin),
                    cusip = VALUES(cusip),
                    exchange = VALUES(exchange),
                    exchange_short_name = VALUES(exchange_short_name),
                    industry = VALUES(industry),
                    website = VALUES(website),
                    description = VALUES(description),
                    ceo = VALUES(ceo),
                    sector = VALUES(sector),
                    country = VALUES(country),
                    full_time_employees = VALUES(full_time_employees),
                    phone = VALUES(phone),
                    address = VALUES(address),
                    city = VALUES(city),
                    state = VALUES(state),
                    zip = VALUES(zip),
                    dcf_diff = VALUES(dcf_diff),
                    dcf = VALUES(dcf),
                    ipo_date = VALUES(ipo_date),
                    image = VALUES(image),
                    default_image = VALUES(default_image),
                    is_etf = VALUES(is_etf),
                    is_actively_trading = VALUES(is_actively_trading),
                    is_adr = VALUES(is_adr),
                    is_fund = VALUES(is_fund),
                    updated_at = CURRENT_TIMESTAMP
            """

            # Map profile data to database fields with proper type conversions
            data = (
                ticker,
                safe_get("Price", convert_type=float),
                safe_get("Beta", convert_type=float),
                safe_get("Average Volume", convert_type=int),
                safe_get("Market Capitalization", convert_type=int),
                safe_get("Last Dividend", convert_type=float),
                safe_get("Range"),
                safe_get("Change", convert_type=float),
                safe_get("Company Name"),
                safe_get("Currency"),
                safe_get("CIK"),
                safe_get("ISIN"),
                safe_get("CUSIP"),
                safe_get("Exchange"),
                safe_get("Exchange Full Name"),
                safe_get("Industry"),
                safe_get("Website"),
                safe_get("Description"),
                safe_get("CEO"),
                safe_get("Sector"),
                safe_get("Country"),
                safe_get("Full Time Employees", convert_type=int),
                safe_get("Phone"),
                safe_get("Address"),
                safe_get("City"),
                safe_get("State"),
                safe_get("ZIP Code"),
                safe_get("DCF Difference", convert_type=float),
                safe_get("DCF", convert_type=float),
                safe_get("IPO Date"),  # Will be converted to date by MySQL
                safe_get("Image"),
                safe_get("Default Image", convert_type=bool),
                safe_get("Is ETF", False, convert_type=bool),
                safe_get("Is Actively Trading", True, convert_type=bool),
                safe_get("Is ADR", False, convert_type=bool),
                safe_get("Is Fund", False, convert_type=bool),
            )

            cursor.execute(insert_query, data)
            conn.commit()

            logger.info(f"Successfully cached complete profile data for {ticker}")
            cursor.close()
            return True

        except Exception as e:
            logger.error(f"Error writing profile data to cache for {ticker}: {e}")
            if conn:
                conn.rollback()
            return False

    def ensure_company_exists(self, ticker: str) -> bool:
        """
        Ensure a company entry exists in the database (creates minimal entry if needed).

        Args:
            ticker (str): The ticker symbol.

        Returns:
            bool: True if company exists or was created, False otherwise.
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()

            # Check if company exists
            cursor.execute("SELECT symbol FROM companies WHERE symbol = %s", (ticker,))
            if cursor.fetchone():
                cursor.close()
                return True

            # Create minimal company entry
            insert_query = """
                INSERT INTO companies (symbol, name, is_actively_trading)
                VALUES (%s, %s, %s)
            """
            cursor.execute(insert_query, (ticker, ticker, True))
            conn.commit()

            logger.info(f"Created minimal company entry for {ticker}")
            cursor.close()
            return True

        except Exception as e:
            logger.error(f"Error ensuring company exists for {ticker}: {e}")
            if conn:
                conn.rollback()
            return False


def get_cache_writer_from_env() -> FMPCacheWriter:
    """
    Create cache writer instance using credentials from environment variables.

    Returns:
        FMPCacheWriter: Configured cache writer instance.
    """
    # Try to load from .env file
    try:
        from dotenv import load_dotenv

        # Look for .env in current directory and parent directories
        env_path = Path.cwd()
        while env_path != env_path.parent:
            env_file = env_path / ".env"
            if env_file.exists():
                load_dotenv(env_file)
                break
            env_path = env_path.parent
    except ImportError:
        logger.debug("python-dotenv not installed, using system environment variables")

    return FMPCacheWriter(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "fmp_cache"),
        port=int(os.getenv("DB_PORT", "3306")),
    )


# Global cache writer instance
_cache_writer = None


def get_cache_writer() -> FMPCacheWriter:
    """Get or create global cache writer instance."""
    global _cache_writer
    if _cache_writer is None:
        _cache_writer = get_cache_writer_from_env()
    return _cache_writer
