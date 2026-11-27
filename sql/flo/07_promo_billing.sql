-- Purpose: How much of the billing VOC is about the "first month 100 won" promotion?
-- Text match on billing reviews, by half-year. Promotion complaints are actionable (UX/FAQ fix).
SELECT
    YEAR(r.created_at) || '-H' || CASE WHEN MONTH(r.created_at) <= 6 THEN 1 ELSE 2 END AS half,
    COUNT(*)                                                                  AS billing_reviews,
    COUNT(*) FILTER (WHERE r.content LIKE '%100원%' OR r.content LIKE '%100 원%') AS promo_reviews,
    ROUND(COUNT(*) FILTER (WHERE r.content LIKE '%100원%' OR r.content LIKE '%100 원%')
          * 100.0 / COUNT(*), 1)                                              AS promo_pct,
    COUNT(*) FILTER (WHERE r.content LIKE '%9,900%' OR r.content LIKE '%9900%') AS mentions_9900
FROM reviews r
JOIN review_labels l USING (review_id)
WHERE r.app_name = 'FLO' AND l.category = 'billing'
GROUP BY half
ORDER BY half;
