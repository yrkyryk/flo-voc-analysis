-- Purpose: What do FLO users write reviews about, and which topics hurt most?
-- Per category: volume, share, average rating, negative share, high-urgency share, churn-signal share.
SELECT
    l.category,
    COUNT(*)                                                        AS reviews,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1)              AS share_pct,
    ROUND(AVG(r.rating), 2)                                         AS avg_rating,
    ROUND(AVG((l.sentiment = 'negative')::INT) * 100, 1)            AS negative_pct,
    ROUND(AVG((l.urgency = 'high')::INT) * 100, 1)                  AS high_urgency_pct,
    ROUND(AVG(l.churn_signal::INT) * 100, 1)                        AS churn_signal_pct
FROM reviews r
JOIN review_labels l USING (review_id)
WHERE r.app_name = 'FLO'
GROUP BY l.category
ORDER BY reviews DESC;
