-- Purpose: Which problem most often comes with a churn signal, per app?
-- churn_rate_pct = share of reviews in that app+category that say they will cancel or switch.
-- Rows with fewer than 10 reviews are dropped as too thin to compare.
SELECT
    r.app_name,
    l.category,
    COUNT(*)                                        AS reviews,
    COUNT(*) FILTER (WHERE l.churn_signal)          AS churn_reviews,
    ROUND(AVG(l.churn_signal::INT) * 100, 1)        AS churn_rate_pct
FROM reviews r
JOIN review_labels l USING (review_id)
WHERE r.created_at >= TIMESTAMP '2026-04-28'
GROUP BY r.app_name, l.category
HAVING COUNT(*) >= 10
ORDER BY r.app_name, churn_rate_pct DESC;
