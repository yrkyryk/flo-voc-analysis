-- Purpose: Deep dive. What exactly do FLO's "first month 100 won" promotion reviews complain about?
-- Billing reviews that mention 100원, split by keyword theme (a review can hit several themes).
WITH promo AS (
    SELECT r.content, r.rating, l.churn_signal
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE r.app_name = 'FLO' AND l.category = 'billing'
      AND (r.content LIKE '%100원%' OR r.content LIKE '%100 원%')
),
themes AS (
    SELECT 'charged_full' AS theme, '정가가 결제됨' AS label,
           COUNT(*) FILTER (WHERE regexp_matches(content, '(9,900|9900|정가|전액)')) AS reviews FROM promo
    UNION ALL SELECT 'refund', '환불 요구', COUNT(*) FILTER (WHERE content LIKE '%환불%') FROM promo
    UNION ALL SELECT 'cancelled', '동의 철회 시 즉시 취소', COUNT(*) FILTER (WHERE regexp_matches(content, '(철회|취소)')) FROM promo
    UNION ALL SELECT 'channel', '결제 경로(구글 인앱)', COUNT(*) FILTER (WHERE regexp_matches(content, '(구글|인앱|플레이스토어)')) FROM promo
)
SELECT
    t.theme,
    t.label,
    t.reviews,
    ROUND(t.reviews * 100.0 / (SELECT COUNT(*) FROM promo), 1)   AS share_pct,
    (SELECT COUNT(*) FROM promo)                                 AS promo_reviews,
    (SELECT ROUND(AVG(rating), 2) FROM promo)                    AS promo_avg_rating,
    (SELECT ROUND(AVG(churn_signal::INT) * 100, 1) FROM promo)   AS promo_churn_pct
FROM themes t
ORDER BY t.reviews DESC;
