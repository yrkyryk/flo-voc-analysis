-- Purpose: Control check for hypothesis 2. Did competitors also drop in 2026 Q3, or was FLO alone?
-- Spotify reviews start 2026-04-28, so Q2 is partial for Spotify.
WITH q AS (
    SELECT
        r.app_name,
        YEAR(r.created_at) || '-Q' || QUARTER(r.created_at)      AS quarter,
        COUNT(*)                                                 AS reviews,
        AVG(r.rating)                                            AS rating,
        AVG((l.category = 'billing')::INT) * 100                 AS billing_pct
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE r.created_at >= '2026-04-01' AND r.created_at < '2026-10-01'
    GROUP BY 1, 2
)
SELECT
    app_name,
    ROUND(MAX(rating) FILTER (WHERE quarter = '2026-Q2'), 2)       AS q2_rating,
    ROUND(MAX(rating) FILTER (WHERE quarter = '2026-Q3'), 2)       AS q3_rating,
    ROUND(MAX(rating) FILTER (WHERE quarter = '2026-Q3')
        - MAX(rating) FILTER (WHERE quarter = '2026-Q2'), 2)       AS rating_change,
    ROUND(MAX(billing_pct) FILTER (WHERE quarter = '2026-Q2'), 1)  AS q2_billing_pct,
    ROUND(MAX(billing_pct) FILTER (WHERE quarter = '2026-Q3'), 1)  AS q3_billing_pct,
    MAX(reviews) FILTER (WHERE quarter = '2026-Q3')                AS q3_reviews
FROM q
GROUP BY app_name
ORDER BY CASE app_name WHEN 'FLO' THEN 1 WHEN 'Melon' THEN 2 ELSE 3 END;
