# DuPont Analysis Tutorial

## Introduction

**DuPont Analysis** is a framework for understanding the components that drive a company’s return on equity (ROE). It breaks down ROE into three key components: net profit margin, asset turnover, and financial leverage. This decomposition helps identify the sources of ROE variations and is widely used for performance benchmarking and financial diagnostics.

---

## The DuPont Formula

The classic formula for DuPont Analysis expands Return on Equity as follows:

\[
ROE = \text{Net Profit Margin} \times \text{Asset Turnover} \times \text{Equity Multiplier}
\]
where:
- \(\text{Net Profit Margin} = \frac{Net\ Income}{Revenue}\)
- \(\text{Asset Turnover} = \frac{Revenue}{Total\ Assets}\)
- \(\text{Equity Multiplier} = \frac{Total\ Assets}{Shareholders'\ Equity}\)

This results in:
\[
ROE = \frac{Net\ Income}{Revenue} \times \frac{Revenue}{Total\ Assets} \times \frac{Total\ Assets}{Shareholders'\ Equity}
\]

---

## Step-by-Step DuPont Analysis

### Step 1: Gather Financial Statements
Retrieve the company's income statement and balance sheet for the relevant period. You will need:
- Net Income
- Total Revenue
- Total Assets
- Shareholders' Equity

### Step 2: Calculate Net Profit Margin
\[
\text{Net Profit Margin} = \frac{Net\ Income}{Revenue}
\]
This ratio shows how much profit is generated for every dollar of sales.

### Step 3: Calculate Asset Turnover
\[
\text{Asset Turnover} = \frac{Revenue}{Total\ Assets}
\]
This ratio measures how efficiently a company uses its assets to generate revenue.

### Step 4: Calculate Equity Multiplier
\[
\text{Equity Multiplier} = \frac{Total\ Assets}{Shareholders'\ Equity}
\]
This ratio is an indicator of financial leverage. A higher multiplier suggests more leverage and therefore more risk.

### Step 5: Compute ROE Using DuPont Formula
Combine all three:
\[
ROE = (Net\ Profit\ Margin) \times (Asset\ Turnover) \times (Equity\ Multiplier)
\]

---

## Practical Example

Suppose a company reports for the year:
- Net Income: $200,000
- Revenue: $2,000,000
- Total Assets: $1,000,000
- Shareholders' Equity: $500,000

1. Net Profit Margin:
\[
\frac{200{,}000}{2{,}000{,}000} = 0.10\ (10\%)
\]
2. Asset Turnover:
\[
\frac{2{,}000{,}000}{1{,}000{,}000} = 2.0
\]
3. Equity Multiplier:
\[
\frac{1{,}000{,}000}{500{,}000} = 2.0
\]
4. ROE:
\[
ROE = 0.10 \times 2.0 \times 2.0 = 0.40\ (40\%)
\]

---

## Extended DuPont Formula

The DuPont model can be further extended to include operating efficiency and tax effects:

\[
ROE = \frac{Net\ Income}{Pre{-}tax\ Income} \times \frac{Pre{-}tax\ Income}{EBIT} \times \frac{EBIT}{Revenue} \times \frac{Revenue}{Assets} \times \frac{Assets}{Equity}
\]

This expanded version covers tax efficiency, interest leverage, operating margin, and asset efficiency within the same framework.

---

## Visualization

```mermaid
graph LR
  Net_Income --> Net_Profit_Margin
  Revenue --> Net_Profit_Margin
  Revenue --> Asset_Turnover
  Total_Assets --> Asset_Turnover
  Total_Assets --> Equity_Multiplier
  Shareholders_Equity --> Equity_Multiplier
  Net_Profit_Margin --> ROE
  Asset_Turnover --> ROE
  Equity_Multiplier --> ROE
```

---

## Interpretation Tips
- Higher ROE via margin: Focus on cost control and pricing power
- Higher ROE via turnover: Efficient use of assets and capital
- Higher ROE via leverage: More risk, use with caution; sustainable only if returns exceed cost of borrowing
- Compare ROE breakdowns across peers and years to spot trends

---

## References & Further Reading
- Investopedia: [DuPont Analysis](https://www.investopedia.com/terms/d/dupontanalysis.asp)
- Corporate finance textbooks

---

## Conclusion

DuPont Analysis is a foundational tool for financial health assessment, giving clarity on how profitability, efficiency, and leverage shape shareholder returns. Use it for benchmarking, diagnostics, and strategic analysis.

