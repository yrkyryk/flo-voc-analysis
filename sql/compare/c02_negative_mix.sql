-- Purpose: What each app's unhappy users complain about.
-- Negative reviews only, so Spotify's large share of praise does not shrink its complaint shares.
-- share_pct is within each app; 'other' is mostly vague anger with no stated reason.
SELECT
    r.app_name,
    l.category,
    COUNT(*)                                                                    AS negative_reviews,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY r.app_name), 1)   AS share_pct
FROM reviews r
JOIN review_labels l USING (review_id)
WHERE r.created_at >= TIMESTAMP '2026-04-28'
  AND l.sentiment = 'negative'
GROUP BY r.app_name, l.category
ORDER BY l.category, r.app_name;
