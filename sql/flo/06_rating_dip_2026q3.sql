-- Purpose: FLO's average rating dropped to ~2.15 in 2026 Q3 (other quarters ~2.91). Which categories drove it?
-- Decomposes the drop into two effects per category (they sum exactly to the total drop):
--   mix_effect  = (share_dip - share_base) * (rating_base - base_avg)
--                 the category got more/less common; hurts if it is a low-rated category growing
--   rate_effect = share_dip * (rating_dip - rating_base)
--                 the category itself got rated lower than before
-- Q3 has only ~48 reviews, so read dip_reviews before trusting a row.
WITH tagged AS (
    SELECT
        l.category,
        r.rating,
        DATE_TRUNC('quarter', r.created_at) = DATE '2026-07-01' AS is_dip
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE r.app_name = 'FLO'
),
totals AS (
    SELECT
        COUNT(*) FILTER (WHERE is_dip)        AS n_dip,
        COUNT(*) FILTER (WHERE NOT is_dip)    AS n_base,
        AVG(rating) FILTER (WHERE is_dip)     AS dip_avg,
        AVG(rating) FILTER (WHERE NOT is_dip) AS base_avg
    FROM tagged
),
per_cat AS (
    SELECT
        t.category,
        COUNT(*) FILTER (WHERE t.is_dip)                 AS dip_reviews,
        COUNT(*) FILTER (WHERE t.is_dip) * 1.0 / ANY_VALUE(x.n_dip)      AS share_dip,
        COUNT(*) FILTER (WHERE NOT t.is_dip) * 1.0 / ANY_VALUE(x.n_base) AS share_base,
        AVG(t.rating) FILTER (WHERE t.is_dip)            AS rating_dip,
        AVG(t.rating) FILTER (WHERE NOT t.is_dip)        AS rating_base,
        ANY_VALUE(x.base_avg)                            AS base_avg
    FROM tagged t
    CROSS JOIN totals x
    GROUP BY t.category
),
effects AS (
    SELECT
        *,
        (share_dip - share_base) * (rating_base - base_avg)        AS mix_effect,
        share_dip * COALESCE(rating_dip - rating_base, 0)          AS rate_effect
    FROM per_cat
)
SELECT
    category,
    dip_reviews,
    ROUND(share_dip * 100, 1)                 AS dip_share_pct,
    ROUND(share_base * 100, 1)                AS base_share_pct,
    ROUND(rating_dip, 2)                      AS rating_dip,
    ROUND(rating_base, 2)                     AS rating_base,
    ROUND(mix_effect, 2)                      AS mix_effect,
    ROUND(rate_effect, 2)                     AS rate_effect,
    ROUND(mix_effect + rate_effect, 2)        AS total_effect
FROM effects
UNION ALL
SELECT
    'TOTAL (dip avg - base avg)', n_dip, NULL, NULL,
    ROUND(dip_avg, 2), ROUND(base_avg, 2), NULL, NULL, ROUND(dip_avg - base_avg, 2)
FROM totals
ORDER BY total_effect ASC NULLS LAST;
