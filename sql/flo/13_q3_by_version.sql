-- Purpose: Rival hypothesis check. If one app update broke something, Q3 low ratings would
-- pile up on one version. Rating and complaint type per version, Q3 2026 only.
SELECT
    r.app_version,
    COUNT(*)                                              AS reviews,
    ROUND(AVG(r.rating), 2)                               AS avg_rating,
    COUNT(*) FILTER (WHERE r.rating = 1)                  AS one_star,
    COUNT(*) FILTER (WHERE l.category = 'billing')        AS billing,
    COUNT(*) FILTER (WHERE l.category = 'playback')       AS playback
FROM reviews r
JOIN review_labels l USING (review_id)
WHERE r.app_name = 'FLO'
  AND r.created_at >= DATE '2026-07-01' AND r.created_at < DATE '2026-10-01'
GROUP BY r.app_version
ORDER BY reviews DESC, r.app_version;
