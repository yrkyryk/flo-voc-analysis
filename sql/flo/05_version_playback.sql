-- Purpose: Do playback/crash complaints spike after certain app versions? (hypothesis candidate)
-- Groups versions by major.minor and keeps versions with enough reviews to compare.
WITH v AS (
    SELECT
        REGEXP_EXTRACT(r.app_version, '^(\d+\.\d+)', 1) AS version,
        r.created_at,
        r.rating,
        l.category
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE r.app_name = 'FLO' AND r.app_version IS NOT NULL
)
SELECT
    version,
    MIN(created_at)::DATE                                         AS first_seen,
    COUNT(*)                                                      AS reviews,
    ROUND(AVG((category = 'playback')::INT) * 100, 1)             AS playback_pct,
    ROUND(AVG(rating), 2)                                         AS avg_rating
FROM v
WHERE version <> ''
GROUP BY version
HAVING COUNT(*) >= 15
ORDER BY first_seen;
