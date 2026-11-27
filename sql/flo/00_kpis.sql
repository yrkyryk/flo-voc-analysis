-- Purpose: Headline numbers for FLO reviews (one row).
SELECT
    COUNT(*)                                                                         AS reviews,
    MIN(r.created_at)::DATE                                                          AS first_date,
    MAX(r.created_at)::DATE                                                          AS last_date,
    ROUND(AVG(r.rating), 2)                                                          AS avg_rating,
    ROUND(AVG((r.rating = 1)::INT) * 100, 1)                                         AS one_star_pct,
    ROUND(AVG((r.reply_content IS NOT NULL)::INT) * 100, 1)                          AS reply_rate_pct,
    ROUND(MEDIAN(DATE_DIFF('minute', r.created_at, r.replied_at) / 60.0)
          FILTER (WHERE r.replied_at >= r.created_at), 1)                            AS median_reply_hours,
    ROUND(AVG(l.churn_signal::INT) * 100, 1)                                         AS churn_signal_pct
FROM reviews r
JOIN review_labels l USING (review_id)
WHERE r.app_name = 'FLO';
