-- Purpose: Headline numbers per app over the window all three apps cover.
-- Spotify's 3,000 collected reviews only reach back to 2026-04-28, so every app is cut to that date.
SELECT
    r.app_name,
    COUNT(*)                                                           AS reviews,
    ROUND(AVG(r.rating), 2)                                            AS avg_rating,
    ROUND(AVG((r.rating = 1)::INT) * 100, 1)                           AS one_star_pct,
    ROUND(AVG((l.sentiment = 'negative')::INT) * 100, 1)               AS negative_pct,
    ROUND(AVG((l.urgency = 'high')::INT) * 100, 1)                     AS high_urgency_pct,
    ROUND(AVG(l.churn_signal::INT) * 100, 1)                           AS churn_signal_pct,
    ROUND(AVG((r.reply_content IS NOT NULL)::INT) * 100, 1)            AS reply_rate_pct
FROM reviews r
JOIN review_labels l USING (review_id)
WHERE r.created_at >= TIMESTAMP '2026-04-28'
GROUP BY r.app_name
ORDER BY r.app_name;
