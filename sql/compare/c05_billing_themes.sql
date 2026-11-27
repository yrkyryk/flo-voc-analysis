-- Purpose: Same "billing" complaint, different cause per app? Common window from 2026-04-28.
-- Keyword themes; a review can hit several themes, so shares do not add up to 100.
WITH b AS (
    SELECT r.app_name, r.content
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE l.category = 'billing' AND r.created_at >= '2026-04-28'
),
t AS (
    SELECT app_name, 'promo' AS theme, '프로모션·체험 조건' AS label,
           regexp_matches(content, '(100원|첫 ?달|무료 ?체험|체험|프로모션|이벤트|할인)') AS hit FROM b
    UNION ALL SELECT app_name, 'cancel', '해지가 어렵다', regexp_matches(content, '(해지|해약|구독 ?취소|취소가 안|취소 방법)') FROM b
    UNION ALL SELECT app_name, 'auto_charge', '모르는 자동결제', regexp_matches(content, '(자동 ?결제|자동으로 결제|몰래|동의 없이|모르게)') FROM b
    UNION ALL SELECT app_name, 'price', '가격·인상', regexp_matches(content, '(가격|인상|비싸|요금이 올|올랐)') FROM b
)
SELECT app_name, theme, label, COUNT(*) AS billing_reviews, ROUND(AVG(hit::INT) * 100, 1) AS share_pct
FROM t
GROUP BY app_name, theme, label
ORDER BY app_name, share_pct DESC;
