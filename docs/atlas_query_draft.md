# DRAFT (not sent): question to the Neighborhood Atlas team

Status: draft for owner review. Nothing has been sent. Do not send without the owner's approval; the owner decides sender and wording.

Subject: Question about reproducing ADI v4.0.1 block-group percentile ranks from ACS tables

Hello,

I am reproducing the block-group Area Deprivation Index (v4.0.1, ACS 2020-2024) from public ACS tables in order to study how ACS sampling error affects classification at percentile cutoffs. I can match the published national percentile ranks closely (Spearman about 0.99) but not exactly, and the public documentation leaves a few construction details open. If you are able to share the following, or point me to where they are documented, I would be grateful:

1. Income variable: median family income (B19113) or median household income (B19013)?
2. The "minor standard shrinkage" in v4/v4.0.1: which variables it is applied to, the shrinkage target (tract?), and the weight formula.
3. How missing or suppressed block-group median values (income, home value, rent, mortgage) are handled before scoring.
4. The definition of the group-quarters suppression flag (data source and denominator) and of "questionable data integrity".
5. Whether v4.0.1 uses the internet-access variable in place of the telephone variable, and its coefficient.
6. How the national percentile is computed from the score (ties, rounding).

I will cite the Atlas appropriately, will not redistribute any ADI values, and am happy to share the (non-ADI) reconstruction code or findings.

Thank you,
[name, affiliation]
