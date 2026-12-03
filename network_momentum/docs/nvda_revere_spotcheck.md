# NVIDIA spot-check: Revere link start dates vs NVIDIA's 10-K filings (run 2026-12-02)

Question: does FactSet Revere date a relationship before it was public? If so, our point-in-time graphs could
leak future information. We compared the first Revere start date of each NVIDIA link (any direction) with the
filing date of the first NVIDIA 10-K that names the partner (SEC EDGAR full-text search, which covers 2001+).

| Partner | First NVIDIA 10-K mention | First Revere start date | Revere date vs 10-K |
|---|---|---|---|
| TSMC | 2002-05-14 | 2003-04-03 (database start) | after |
| ASE (Advanced Semiconductor Engineering) | 2002-05-14 | 2003-04-03 (database start) | after |
| Micron | 2002-05-14 | 2003-07-27 | after |
| Amkor | 2003-04-25 | 2003-07-27 | after, by 3 months |
| Intel | 2002-05-14 | 2004-06-30 | after |
| Super Micro | 2010-03-18 | 2010-04-08 | after, by 3 weeks |
| Google / Alphabet | 2009-03-13 | 2016-04-14 | after, by 7 years |
| Facebook / Meta | 2015-03-12 | 2016-04-14 | after, by 1 year |
| Dell | 2002-05-14 | 2017-03-08 | after |
| Microsoft | 2002-05-14 | 2019-08-08 | after |
| Amazon | 2017-03-01 | 2014-04-04 | **before**, by 3 years |
| Oracle | 2018-02-28 | 2010-04-08 | **before**, by 8 years |

Result: 10 of 12 Revere start dates are on or after NVIDIA's own first 10-K mention, often by months or years,
so Revere is if anything late, not early. The two earlier dates (Amazon 2014, Oracle 2010) are not evidence of
look-ahead on their own: Revere also records relationships from press releases and the partner's filings (for
example, cloud providers announcing NVIDIA GPU instances), which NVIDIA's 10-K does not have to mention.
Limits: a 10-K mention is not proof of a supply relationship (Intel, Microsoft and Dell also appear as
competitors or platform partners), and EDGAR full-text search starts in 2001.
