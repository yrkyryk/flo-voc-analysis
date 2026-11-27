-- Purpose: EDA. How does FLO's average rating move by quarter, and does billing VOC move with it?
-- This is where the 2026 Q3 dip (the starting point of hypothesis 2) was spotted.
-- billing_pct = share of the quarter's reviews labeled billing. Quarters have ~40-120 reviews.
SELECT
    YEAR(r.created_at) || '-Q' || QUARTER(r.created_at)                     AS quarter,
    COUNT(*)                                                                AS reviews,
    ROUND(AVG(r.rating), 2)                                                 AS avg_rating,
    ROUND(AVG((l.category = 'billing')::INT) * 100, 1)                      AS billing_pct,
    ROUND(AVG((l.sentiment = 'negative')::INT) * 100, 1)                    AS negative_pct
FROM reviews r
JOIN review_labels l USING (review_id)
WHERE r.app_name = 'FLO'
GROUP BY quarter
ORDER BY quarter;
