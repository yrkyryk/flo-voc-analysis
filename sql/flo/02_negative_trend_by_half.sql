-- Purpose: How has the mix of complaints changed over time?
-- Negative reviews only, by half-year (quarters are too thin: ~40-120 reviews each).
-- share_pct = category share within that half-year, so periods of different size compare fairly.
WITH neg AS (
    SELECT
        YEAR(r.created_at) || '-H' || CASE WHEN MONTH(r.created_at) <= 6 THEN 1 ELSE 2 END AS half,
        l.category
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE r.app_name = 'FLO' AND l.sentiment = 'negative'
)
SELECT
    half,
    category,
    COUNT(*)                                                             AS reviews,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY half), 1)  AS share_pct
FROM neg
GROUP BY half, category
ORDER BY half, reviews DESC;
