-- Migration: Create company_profile table with full FMP API field mapping
-- Date: 2025-10-24
-- Purpose: Replace limited companies table with complete profile data storage

-- Create company_profile table with all FMP API fields
CREATE TABLE IF NOT EXISTS company_profile (
    -- Primary identifier
    symbol VARCHAR(20) NOT NULL PRIMARY KEY,
    
    -- Price and Market Data
    price DECIMAL(20, 4) NULL,
    beta DECIMAL(10, 6) NULL,
    vol_avg BIGINT NULL COMMENT 'Average Volume',
    mkt_cap BIGINT NULL COMMENT 'Market Capitalization',
    last_div DECIMAL(10, 4) NULL COMMENT 'Last Dividend',
    `range` VARCHAR(50) NULL COMMENT 'Price Range',
    changes DECIMAL(20, 4) NULL COMMENT 'Price Change',
    company_name VARCHAR(255) NULL,
    currency VARCHAR(10) NULL,
    cik VARCHAR(20) NULL COMMENT 'Central Index Key (SEC)',
    isin VARCHAR(20) NULL COMMENT 'International Securities Identification Number',
    cusip VARCHAR(20) NULL COMMENT 'Committee on Uniform Securities Identification Procedures',
    
    -- Exchange Information
    exchange VARCHAR(50) NULL COMMENT 'Exchange Short Name',
    exchange_short_name VARCHAR(20) NULL,
    
    -- Business Information
    industry VARCHAR(100) NULL,
    website VARCHAR(500) NULL,
    description TEXT NULL,
    ceo VARCHAR(255) NULL,
    sector VARCHAR(100) NULL,
    country VARCHAR(100) NULL,
    full_time_employees INT NULL,
    phone VARCHAR(50) NULL,
    address VARCHAR(500) NULL,
    city VARCHAR(100) NULL,
    state VARCHAR(100) NULL,
    zip VARCHAR(20) NULL,
    
    -- Valuation Metrics
    dcf_diff DECIMAL(20, 4) NULL COMMENT 'DCF Difference',
    dcf DECIMAL(20, 4) NULL COMMENT 'Discounted Cash Flow',
    
    -- Dates
    ipo_date DATE NULL,
    
    -- Metadata flags
    image VARCHAR(500) NULL COMMENT 'Company logo URL',
    default_image BOOLEAN NULL,
    is_etf BOOLEAN DEFAULT FALSE,
    is_actively_trading BOOLEAN DEFAULT TRUE,
    is_adr BOOLEAN DEFAULT FALSE COMMENT 'American Depositary Receipt',
    is_fund BOOLEAN DEFAULT FALSE,
    
    -- Cache metadata
    cached_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    -- Indexes for performance
    INDEX idx_symbol (symbol),
    INDEX idx_company_name (company_name),
    INDEX idx_exchange (exchange),
    INDEX idx_sector (sector),
    INDEX idx_industry (industry),
    INDEX idx_country (country),
    INDEX idx_is_etf (is_etf),
    INDEX idx_is_actively_trading (is_actively_trading),
    INDEX idx_cached_at (cached_at)
    
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Complete company profile data from FMP API';

-- Migrate existing data from companies table to company_profile
INSERT INTO company_profile (
    symbol, 
    company_name, 
    exchange, 
    currency, 
    country, 
    is_etf, 
    is_actively_trading,
    cached_at
)
SELECT 
    symbol,
    name AS company_name,
    exchange,
    currency,
    country,
    is_etf,
    is_actively_trading,
    created_at AS cached_at
FROM companies
WHERE symbol NOT IN (SELECT symbol FROM company_profile)
ON DUPLICATE KEY UPDATE
    company_name = VALUES(company_name),
    exchange = VALUES(exchange),
    currency = VALUES(currency),
    country = VALUES(country),
    is_etf = VALUES(is_etf),
    is_actively_trading = VALUES(is_actively_trading);

-- Add a note comment
-- The companies table can be kept for backward compatibility or dropped later
-- DROP TABLE IF EXISTS companies;  -- Uncomment to remove old table
