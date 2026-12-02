# Forecast observation-date lookup correction

The original protocol remains frozen. Its first implementation required an issuer's observation date to equal the global archive update date. The March 24, 2025 pre-release commit contains McCormick observations dated March 23 and March 16, but no March 24 observations. This made the first implementation incorrectly report the target as absent.

Correct the lookup for every fixed record uniformly: within the same selected pre-release commit, retrieve observations strictly before release and at most 14 calendar days old; select the latest observation for the exact target quarter. Preserve duplicate latest rows as ambiguous. Do not substitute another quarter, relax freshness, or use a later commit. Preserve the first-pass coverage file and original query caches. This changes coverage extraction, not any forecast model, outcome selection, accuracy score, or trading result.
