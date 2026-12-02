# WRDS historical estimates: authenticated access follow-up

Observed November 28, 2026, approximately 19:36 UTC, through the user's authorized school browser session. This supersedes the **current-access uncertainty** in the earlier [Zacks preflight](zacks-estimates-source-preflight.md), while preserving that earlier expired-session observation as history.

Authentication was restored. The live [Zacks product page](https://wrds-www.wharton.upenn.edu/pages/get-data/zacks-investment-research/) explicitly stated that the institution did not have access and identified the required product as `zacks_all`.

The [Products Available on WRDS](https://wrds-www.wharton.upenn.edu/users/products/) page explains that its Included and Subscribed columns use checkmarks and that green rows indicate access. Its rendered table showed:

| Product | Included check | Subscribed check | Interpretation |
| --- | --- | --- | --- |
| `zacks_all` — Zacks Investment Research | No | No | Full product not entitled; consistent with explicit product denial |
| `tr_ibes` — LSEG IBES Historical Estimates | No | No | No subscription shown |
| `estimize_estimates_consensus` | No | No | No subscription shown |
| `factset_ff_usc`, `factset_ff_int` — fundamentals | No | No | FactSet brand presence does not establish fundamentals or estimates access |
| `factset_revere_supply_chain` | No | Yes | Relationship data subscribed; distinct from analyst estimates |
| `factset_revere_common`, `factset_revere_geo_rev`, `factset_revere_ind_class` | No | Yes | Revere products subscribed |
| `zacksamp_all`, `ibessamp_kpi`, `trsamp_all`, `factsamp_all`, `factsamp_revere` | Yes | Yes | Explicit sample products; not full historical estimates entitlement |

This is a manually transcribed browser observation of the visible table/checkmark markup, not a saved full-page export or a claim about every possible source available to UMass. No credentials, cookies or account identifiers were extracted. The inspection changed only the table's display length to show all products. No data query or download was initiated, and nothing was placed in Downloads.

The next clean shared-calibration test remains gated on a source with documented, matching consensus/actual EPS basis and historical availability timing. An institutional login alone does not satisfy that gate. Sample products or public archives cannot silently substitute for a full historical product. The existing model results and frozen paper forecasts are unchanged.

See the [continuing research log](research-log.md) for the experiment history and current decisions.
