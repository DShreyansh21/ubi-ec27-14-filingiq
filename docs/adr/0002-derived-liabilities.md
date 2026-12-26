# ADR 2: Calculate missing liabilities and record where every value came from

**Status:** accepted

## Context
Companies choose different SEC tags for the same idea. Amazon, Intel and Oracle do not report the
`Liabilities` tag at all, so their debt to equity ratio could not be calculated.

## Decision
- Map each of our six concepts to a list of SEC tags in priority order.
- When a company never reports liabilities, calculate them:
  `LiabilitiesAndStockholdersEquity - total equity`.
- Store the tag used, or `derived: ...`, in `financial_facts.source_tag`.

## Why
The formula is the accounting identity itself, so the value is exact. The source tag lets a reviewer trace
any number back to SEC and see which values we calculated. The app shows this on the Data quality page.

## Alternatives
- **Leave the ratio empty:** three of ten companies would drop out of the comparison.
- **Add up individual liability lines:** the lines differ by company and are easy to miss.

## Consequences
Calculated rows always satisfy assets = liabilities + equity. The balance sheet check therefore
leaves them out, so it cannot pass just because of our own formula.
