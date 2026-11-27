-- Purpose: How common are mixed reviews (praise and complaint in one review), per app and star rating?
-- These are exactly the reviews a one-label-per-review scheme flattens.
WITH per_review AS (
    SELECT r.app_name, r.rating, d.review_id,
           COUNT(*) FILTER (WHERE a.polarity = 'praise')    AS n_praise,
           COUNT(*) FILTER (WHERE a.polarity = 'complaint') AS n_complaint
    FROM aspect_done d
    JOIN reviews r USING (review_id)
    LEFT JOIN review_aspects a USING (review_id)
    GROUP BY r.app_name, r.rating, d.review_id
)
SELECT
    app_name,
    COUNT(*)                                                                         AS reviews,
    ROUND(AVG((n_praise > 0 AND n_complaint > 0)::INT) * 100, 1)                      AS mixed_pct,
    ROUND(AVG((n_praise > 0 AND n_complaint = 0)::INT) * 100, 1)                      AS praise_only_pct,
    ROUND(AVG((n_praise = 0 AND n_complaint > 0)::INT) * 100, 1)                      AS complaint_only_pct,
    ROUND(AVG((n_praise = 0 AND n_complaint = 0)::INT) * 100, 1)                      AS no_topic_pct,
    ROUND(AVG((n_complaint > 0)::INT) FILTER (WHERE rating >= 4) * 100, 1)            AS complaint_in_4_5_star_pct,
    ROUND(AVG((n_praise > 0)::INT) FILTER (WHERE rating <= 2) * 100, 1)               AS praise_in_1_2_star_pct
FROM per_review
GROUP BY app_name
ORDER BY CASE app_name WHEN 'FLO' THEN 1 WHEN 'Melon' THEN 2 ELSE 3 END;
