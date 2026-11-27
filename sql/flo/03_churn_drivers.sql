-- Purpose: Which problems push users to say they will cancel or switch apps?
-- churn_share_pct = this category's share of all churn-signal reviews (where to act first).
-- churn_rate_pct  = how often a review in this category carries a churn signal (how severe).
SELECT
    l.category,
    COUNT(*) FILTER (WHERE l.churn_signal)                                             AS churn_reviews,
    ROUND(COUNT(*) FILTER (WHERE l.churn_signal) * 100.0
          / SUM(COUNT(*) FILTER (WHERE l.churn_signal)) OVER (), 1)                    AS churn_share_pct,
    COUNT(*)                                                                           AS reviews,
    ROUND(AVG(l.churn_signal::INT) * 100, 1)                                           AS churn_rate_pct
FROM reviews r
JOIN review_labels l USING (review_id)
WHERE r.app_name = 'FLO'
GROUP BY l.category
HAVING COUNT(*) FILTER (WHERE l.churn_signal) > 0
ORDER BY churn_reviews DESC;
