# CIZ delisting-flag implementation correction

The first account implementation incorrectly required MthDelFlg Y when MthRetFlg was DE. The source contains no Y values for that field. The first run therefore reports unresolved accounts; preserve its original code, freeze and output without treating those stops as evidence against the signal.

The [WRDS field definition](https://wrds-www.wharton.upenn.edu/data-dictionary/crsp_a_stock/wrds_msfv2_query/mthdelflg/) identifies A as an included amount-based delisting return and P as an included price-based return. G and M indicate an excluded gap/missing return; V is partial value; N is not applicable. The corrected implementation accepts DE combined with A or P as a recorded complete-return observation. V, G, M, unexpected combinations, missing values and unsupported return flags remain unresolved. IP remains an incomplete-period return; it is not silently admitted as a complete holding-month return.

Keep the original 187,516 formation targets, identity/calendar correction, eligibility, signals, dates, transaction costs, benchmarks, coverage requirements and inference rules unchanged. Corrected account output goes in `output/wrds_customer_momentum_identity_v2/accounts_ciz_v2/`, with a separate code/input freeze before the rerun. This is a documented vendor-code correction, not a strategy retuning or a choice of a favorable result.

Even accepted provider delisting returns do not independently establish when cash was actually received or whether a closing trade could be executed. Those limitations remain explicit and cannot support a verified trading-edge claim.
