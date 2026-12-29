# DRAFT (not sent): question to the Neighborhood Atlas team

Status: draft for owner review. Nothing has been sent. Do not send without the owner's approval; the owner decides sender, recipient and wording. Recipient not yet identified (check the Contact page at neighborhoodatlas.medicine.wisc.edu).

Subject: Three questions about reproducing ADI v4.0.1 block-group percentile ranks from ACS tables

Hello,

I am reproducing the block-group Area Deprivation Index (v4.0.1, ACS 2020-2024) from public ACS tables in order to study how ACS sampling error affects classification at percentile cutoffs. Using median household income and the Singh (2003) variables and coefficients, I match the published national percentile ranks closely (Spearman about 0.99, agreement of about 97% at the 85th and 90th percentile cutoffs) but not exactly. If you are able to answer the following, or point me to where they are documented, I would be grateful:

1. **Shrinkage.** The Atlas changelog describes v4 as using "minor standard shrinkage" and v4.0.1 as using "minor refined shrinkage ... to improve precision", but I could not find a description of the method. Which variables is it applied to, what is the shrinkage target (for example the parent census tract), and what is the weighting formula?

2. **Scaling of the score.** The Singh et al. coefficients, applied to the unstandardized inputs, make the score depend almost entirely on median household income and median home value (as also noted by Petterson, Health Affairs Scholar 2023). In my reconstruction the published ranks behave as though median income carries only about one third of its published weight relative to home value. Are the inputs entered in dollars as published, or are they scaled or transformed (for example, income in different units or a different transformation) before the coefficients are applied?

3. **Missing medians.** The Atlas ReadMe and FAQ describe the suppression codes but not how a block group's missing or unreliable median values (income, home value, rent, mortgage) are filled before scoring. Are they imputed from the tract or county, and in what order?

I will cite the Atlas appropriately, will not redistribute any ADI values, and am happy to share the (non-ADI) reconstruction code or findings.

Thank you,
[name, affiliation]
