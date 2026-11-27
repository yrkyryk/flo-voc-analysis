-- Purpose: Timing check. If promo confusion drives the dip, months with more promo complaints
-- should have lower ratings, and the Q4 rebound should come with fewer of them.
-- Promo match also catches the typo '100워니'; the leading guard skips prices like 1,100원.
-- The last month is partial (data runs to the collection date).
WITH t AS (
    SELECT
        STRFTIME(r.created_at, '%Y-%m')                                 AS month,
        r.rating,
        l.category,
        regexp_matches(r.content, '(^|[^0-9,])100 ?(원|워니)')                     AS mentions_promo
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE r.app_name = 'FLO' AND r.created_at >= DATE '2026-04-01'
)
SELECT
    month,
    COUNT(*)                                                             AS reviews,
    ROUND(AVG(rating), 2)                                                AS avg_rating,
    COUNT(*) FILTER (WHERE category = 'billing')                         AS billing,
    COUNT(*) FILTER (WHERE category = 'billing' AND mentions_promo)      AS billing_promo,
    COUNT(*) FILTER (WHERE category = 'praise')                          AS praise,
    ROUND(AVG(rating) FILTER (WHERE category <> 'billing'), 2)           AS avg_rating_without_billing
FROM t
GROUP BY month
ORDER BY month;
