"""FMP Cached Module - Database-backed implementation"""

__docformat__ = "google"

import importlib.util
import os
from datetime import datetime, timedelta

import mysql.connector
import numpy as np
import pandas as pd
from tqdm import tqdm

from financetoolkit import helpers
from financetoolkit.utilities import logger_model

logger = logger_model.get_logger()

# Check if yfinance is installed
yf_spec = importlib.util.find_spec("yfinance")
ENABLE_YFINANCE = yf_spec is not None


class FMPCachedModel:
    """
    A cached implementation of FMP data fetcher that retrieves data from MySQL database
    instead of making API calls.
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
        Initialize the cached FMP model with database connection parameters.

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

    def get_historical_data(
        self,
        ticker: str,
        api_key: str = "",  # Not used but kept for signature compatibility
        start: str | None = None,
        end: str | None = None,
        interval: str = "1d",
        return_column: str = "Adj Close",
        risk_free_rate: pd.DataFrame = pd.DataFrame(),
        include_dividends: bool = True,
        divide_ohlc_by: int | float | None = None,
        sleep_timer: bool = True,  # Not used but kept for signature compatibility
        user_subscription: str = "Free",  # Not used but kept for signature compatibility
    ) -> pd.DataFrame:
        """
        Retrieves historical stock data from MySQL cache for the given ticker.

        Args:
            ticker (str): The ticker symbol to retrieve data for.
            api_key (str): Not used (kept for API compatibility).
            start (str, optional): Start date in 'YYYY-MM-DD' format. Defaults to None.
            end (str, optional): End date in 'YYYY-MM-DD' format. Defaults to None.
            interval (str, optional): Data interval. Defaults to '1d'.
            return_column (str, optional): Column to use for return calculations. Defaults to 'Adj Close'.
            risk_free_rate (pd.DataFrame, optional): Risk free rate data. Defaults to empty DataFrame.
            include_dividends (bool, optional): Whether to include dividends. Defaults to True.
            divide_ohlc_by (int | float | None, optional): Value to divide OHLC by. Defaults to None.
            sleep_timer (bool, optional): Not used (kept for API compatibility).
            user_subscription (str): Not used (kept for API compatibility).

        Returns:
            pd.DataFrame: Historical stock data from cache.
        """
        conn = self._get_connection()
        cursor = conn.cursor(dictionary=True)

        try:
            # Build query
            query = """
                SELECT date, open, high, low, close, adj_close, volume
                FROM historical_prices_daily
                WHERE symbol = %s
            """
            params = [ticker]

            if start:
                query += " AND date >= %s"
                params.append(start)
            if end:
                query += " AND date <= %s"
                params.append(end)

            query += " ORDER BY date ASC"

            cursor.execute(query, params)
            results = cursor.fetchall()

            if not results:
                logger.warning(f"No cached data found for {ticker}")
                return pd.DataFrame()

            # Convert to DataFrame
            df = pd.DataFrame(results)
            df["date"] = pd.to_datetime(df["date"])
            df = df.set_index("date")

            # Rename columns to match FMP format
            df = df.rename(
                columns={
                    "open": "Open",
                    "high": "High",
                    "low": "Low",
                    "close": "Close",
                    "adj_close": "Adj Close",
                    "volume": "Volume",
                }
            )
            
            # Convert Decimal types to float for pandas compatibility
            for col in ["Open", "High", "Low", "Close", "Adj Close", "Volume"]:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce")

            # Convert index to period
            df.index = df.index.to_period(freq="D")

            if divide_ohlc_by:
                np.seterr(divide="ignore", invalid="ignore")
                df = df.div(divide_ohlc_by)

            if include_dividends:
                # For now, set dividends to 0 as we don't have dividend cache
                df["Dividends"] = 0

            # Remove duplicates
            df = df.loc[~df.index.duplicated(keep="first")]

            # Enrich with calculated metrics
            df = helpers.enrich_historical_data(
                historical_data=df,
                start=start,
                end=end,
                return_column=return_column,
                risk_free_rate=risk_free_rate,
            )

            return df

        except Exception as e:
            logger.error(f"Error fetching cached historical data for {ticker}: {e}")
            return pd.DataFrame()
        finally:
            cursor.close()

    def get_historical_statistics(self, ticker: str, api_key: str = "") -> pd.Series:
        """
        Retrieve statistics about ticker's historical data from cache using company_profile table.

        Args:
            ticker (str): The ticker to retrieve statistics for.
            api_key (str): Not used (kept for API compatibility).

        Returns:
            pd.Series: Statistics for the given ticker.
        """
        conn = self._get_connection()
        cursor = conn.cursor(dictionary=True)

        try:
            query = """
                SELECT currency, exchange, industry as instrument_type
                FROM company_profile
                WHERE symbol = %s
            """
            cursor.execute(query, (ticker,))
            result = cursor.fetchone()

            profile_df = pd.Series(
                [np.nan] * 9,
                index=[
                    "Currency",
                    "Symbol",
                    "Exchange Name",
                    "Instrument Type",
                    "First Trade Date",
                    "Regular Market Time",
                    "GMT Offset",
                    "Timezone",
                    "Exchange Timezone Name",
                ],
                dtype=object,
            )

            if result:
                profile_df.loc["Currency"] = result.get("currency")
                profile_df.loc["Symbol"] = ticker
                profile_df.loc["Exchange Name"] = result.get("exchange")
                profile_df.loc["Instrument Type"] = result.get("instrument_type")

            return profile_df

        except Exception as e:
            logger.error(f"Error fetching cached statistics for {ticker}: {e}")
            return pd.Series()
        finally:
            cursor.close()

    def get_profile(
        self,
        tickers: list[str] | str,
        api_key: str = "",
        progress_bar: bool = True,
        user_subscription: str = "Free",
    ) -> tuple[pd.DataFrame, list[str]]:
        """
        Gives information about company profiles from cache using the new company_profile table.

        Args:
            tickers (list or str): Company ticker(s).
            api_key (str): Not used (kept for API compatibility).
            progress_bar (bool): Whether to show progress bar. Defaults to True.
            user_subscription (str): Not used (kept for API compatibility).

        Returns:
            tuple: (DataFrame with profile data, list of tickers with no data)
        """
        if isinstance(tickers, str):
            ticker_list = [tickers]
        elif isinstance(tickers, list):
            ticker_list = tickers
        else:
            raise ValueError(f"Type for the tickers ({type(tickers)}) variable is invalid.")

        conn = self._get_connection()
        cursor = conn.cursor(dictionary=True)

        profile_dict = {}
        no_data = []

        ticker_iterator = (
            tqdm(ticker_list, desc="Obtaining cached company profiles")
            if progress_bar
            else ticker_list
        )

        try:
            for ticker in ticker_iterator:
                query = """
                    SELECT symbol, price, beta, vol_avg, mkt_cap, last_div, `range`, changes,
                           company_name, currency, cik, isin, cusip, exchange, exchange_short_name,
                           industry, website, description, ceo, sector, country, full_time_employees,
                           phone, address, city, state, zip, dcf_diff, dcf, ipo_date,
                           image, default_image, is_etf, is_actively_trading, is_adr, is_fund
                    FROM company_profile
                    WHERE symbol = %s
                """
                cursor.execute(query, (ticker,))
                result = cursor.fetchone()

                if result:
                    # Convert to DataFrame format matching FMP API structure
                    profile_series = pd.Series(
                        {
                            "Symbol": result["symbol"],
                            "Price": result["price"],
                            "Beta": result["beta"],
                            "Average Volume": result["vol_avg"],
                            "Market Capitalization": result["mkt_cap"],
                            "Last Dividend": result["last_div"],
                            "Range": result["range"],
                            "Change": result["changes"],
                            "Company Name": result["company_name"],
                            "Currency": result["currency"],
                            "CIK": result["cik"],
                            "ISIN": result["isin"],
                            "CUSIP": result["cusip"],
                            "Exchange": result["exchange"],
                            "Exchange Full Name": result["exchange_short_name"],
                            "Industry": result["industry"],
                            "Website": result["website"],
                            "Description": result["description"],
                            "CEO": result["ceo"],
                            "Sector": result["sector"],
                            "Country": result["country"],
                            "Full Time Employees": result["full_time_employees"],
                            "Phone": result["phone"],
                            "Address": result["address"],
                            "City": result["city"],
                            "State": result["state"],
                            "ZIP Code": result["zip"],
                            "DCF Difference": result["dcf_diff"],
                            "DCF": result["dcf"],
                            "IPO Date": result["ipo_date"],
                            "Image": result["image"],
                            "Default Image": result["default_image"],
                            "Is ETF": result["is_etf"],
                            "Is Actively Trading": result["is_actively_trading"],
                            "Is ADR": result["is_adr"],
                            "Is Fund": result["is_fund"],
                        }
                    )
                    profile_dict[ticker] = profile_series
                else:
                    no_data.append(ticker)

            if profile_dict:
                profile_dataframe = pd.concat(profile_dict, axis=1)
                return profile_dataframe, no_data

            return pd.DataFrame(), no_data

        except Exception as e:
            logger.error(f"Error fetching cached profiles: {e}")
            return pd.DataFrame(), ticker_list
        finally:
            cursor.close()

    def get_quote(
        self,
        tickers: list[str] | str,
        api_key: str = "",
        progress_bar: bool = True,
        user_subscription: str = "Free",
    ) -> tuple[pd.DataFrame, list[str]]:
        """
        Gives information about the quote of companies from cache (latest price data).

        Args:
            tickers (list or str): Company ticker(s).
            api_key (str): Not used (kept for API compatibility).
            progress_bar (bool): Whether to show progress bar. Defaults to True.
            user_subscription (str): Not used (kept for API compatibility).

        Returns:
            tuple: (DataFrame with quote data, list of tickers with no data)
        """
        if isinstance(tickers, str):
            ticker_list = [tickers]
        elif isinstance(tickers, list):
            ticker_list = tickers
        else:
            raise ValueError(f"Type for the tickers ({type(tickers)}) variable is invalid.")

        conn = self._get_connection()
        cursor = conn.cursor(dictionary=True)

        quote_dict = {}
        no_data = []

        ticker_iterator = (
            tqdm(ticker_list, desc="Obtaining cached company quotes")
            if progress_bar
            else ticker_list
        )

        try:
            for ticker in ticker_iterator:
                query = """
                    SELECT symbol, date, close as price, open, high, low, volume,
                           `change`, change_percent
                    FROM historical_prices_daily
                    WHERE symbol = %s
                    ORDER BY date DESC
                    LIMIT 1
                """
                cursor.execute(query, (ticker,))
                result = cursor.fetchone()

                if result:
                    quote_series = pd.Series(
                        {
                            "Symbol": result["symbol"],
                            "Price": float(result["price"]) if result["price"] else None,
                            "Open": float(result["open"]) if result["open"] else None,
                            "Day High": float(result["high"]) if result["high"] else None,
                            "Day Low": float(result["low"]) if result["low"] else None,
                            "Volume": int(result["volume"]) if result["volume"] else None,
                            "Change": float(result["change"]) if result["change"] else None,
                            "Change %": (
                                float(result["change_percent"])
                                if result["change_percent"]
                                else None
                            ),
                        }
                    )
                    quote_dict[ticker] = quote_series
                else:
                    no_data.append(ticker)

            if quote_dict:
                quote_dataframe = pd.concat(quote_dict, axis=1)
                return quote_dataframe, no_data

            return pd.DataFrame(), no_data

        except Exception as e:
            logger.error(f"Error fetching cached quotes: {e}")
            return pd.DataFrame(), ticker_list
        finally:
            cursor.close()

    # Placeholder methods for API compatibility - these would need cache tables to implement
    def get_financial_data(
        self, url: str, sleep_timer: bool = True, raw: bool = False, user_subscription: str = "Free"
    ) -> pd.DataFrame:
        """Placeholder - not implemented in cached version."""
        logger.warning("get_financial_data not implemented in cached version")
        return pd.DataFrame()

    def get_financial_statement(
        self,
        ticker: str,
        statement: str = "",
        api_key: str = "",
        quarter: bool = False,
        start_date: str | None = None,
        end_date: str | None = None,
        sleep_timer: bool = True,
        user_subscription: str = "Free",
    ) -> pd.DataFrame:
        """Placeholder - not implemented in cached version."""
        logger.warning("get_financial_statement not implemented in cached version")
        return pd.DataFrame()

    def get_intraday_data(
        self,
        ticker: str,
        api_key: str = "",
        start: str | None = None,
        end: str | None = None,
        interval: str = "1hour",
        return_column: str = "Close",
        sleep_timer: bool = True,
        user_subscription: str = "Free",
    ) -> pd.DataFrame:
        """Placeholder - not implemented in cached version."""
        logger.warning("get_intraday_data not implemented in cached version")
        return pd.DataFrame()

    def get_revenue_segmentation(
        self,
        tickers: str | list[str],
        method: str = "",
        api_key: str = "",
        quarter: bool = False,
        start_date: str | None = None,
        end_date: str | None = None,
        sleep_timer: bool = False,
        progress_bar: bool = True,
        user_subscription: str = "Free",
    ) -> tuple[pd.DataFrame, list[str]]:
        """Placeholder - not implemented in cached version."""
        logger.warning("get_revenue_segmentation not implemented in cached version")
        return pd.DataFrame(), []

    def get_analyst_estimates(
        self,
        tickers: str | list[str],
        api_key: str = "",
        quarter: bool = False,
        start_date: str | None = None,
        rounding: int | None = 4,
        sleep_timer: bool = False,
        progress_bar: bool = True,
        user_subscription: str = "Free",
    ) -> tuple[pd.DataFrame, list[str]]:
        """Placeholder - not implemented in cached version."""
        logger.warning("get_analyst_estimates not implemented in cached version")
        return pd.DataFrame(), []

    def get_rating(
        self,
        tickers: list[str] | str,
        api_key: str = "",
        progress_bar: bool = True,
        user_subscription: str = "Free",
    ) -> tuple[pd.DataFrame, list[str]]:
        """Placeholder - not implemented in cached version."""
        logger.warning("get_rating not implemented in cached version")
        return pd.DataFrame(), []

    def get_earnings_calendar(
        self,
        tickers: list[str] | str,
        api_key: str = "",
        start_date: str | None = None,
        end_date: str | None = None,
        actual_dates: bool = True,
        sleep_timer: bool = False,
        progress_bar: bool = True,
        user_subscription: str = "Free",
    ) -> tuple[pd.DataFrame, list[str]]:
        """Placeholder - not implemented in cached version."""
        logger.warning("get_earnings_calendar not implemented in cached version")
        return pd.DataFrame(), []

    def get_dividend_calendar(
        self,
        tickers: list[str] | str,
        api_key: str = "",
        start_date: str | None = None,
        end_date: str | None = None,
        sleep_timer: bool = False,
        progress_bar: bool = True,
        user_subscription: str = "Free",
    ) -> tuple[pd.DataFrame, list[str]]:
        """Placeholder - not implemented in cached version."""
        logger.warning("get_dividend_calendar not implemented in cached version")
        return pd.DataFrame(), []

    def get_esg_scores(
        self,
        tickers: list[str] | str,
        api_key: str = "",
        quarter: bool = False,
        start_date: str | None = None,
        end_date: str | None = None,
        sleep_timer: bool = False,
        progress_bar: bool = True,
        user_subscription: str = "Free",
    ) -> tuple[pd.DataFrame, list[str]]:
        """Placeholder - not implemented in cached version."""
        logger.warning("get_esg_scores not implemented in cached version")
        return pd.DataFrame(), []


# Create a global instance for backward compatibility
_cached_instance = None


def get_cached_instance(
    host: str = "localhost",
    user: str = "root",
    password: str = "",
    database: str = "fmp_cache",
    port: int = 3306,
) -> FMPCachedModel:
    """Get or create a global cached FMP model instance."""
    global _cached_instance
    if _cached_instance is None:
        _cached_instance = FMPCachedModel(
            host=host, user=user, password=password, database=database, port=port
        )
    return _cached_instance
