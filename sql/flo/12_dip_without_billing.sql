-- Purpose: Say how much billing pulled the 2026 Q3 rating down in plain stars and counts:
-- the Q3 average with and without billing reviews, next to the other quarters' average.
WITH t AS (
    SELECT
        r.rating,
        l.category = 'billing'                                     AS is_billing,
        DATE_TRUNC('quarter', r.created_at) = DATE '2026-07-01'    AS is_q3
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE r.app_name = 'FLO'
)
SELECT 'base' AS key, '다른 분기' AS label, ROUND(AVG(rating), 2) AS avg_rating,
       COUNT(*) AS reviews, COUNT(*) FILTER (WHERE is_billing) AS billing_reviews,
       COUNT(*) FILTER (WHERE rating = 1) AS one_star,
       COUNT(*) FILTER (WHERE rating = 1 AND is_billing) AS one_star_billing,
       ROUND(COUNT(*) FILTER (WHERE rating = 1 AND is_billing) * 100.0 / COUNT(*) FILTER (WHERE rating = 1), 1) AS billing_share_of_one_star
FROM t WHERE NOT is_q3
UNION ALL
SELECT 'q3_without_billing', '3분기, 결제 리뷰 빼면', ROUND(AVG(rating), 2),
       COUNT(*), 0, COUNT(*) FILTER (WHERE rating = 1), 0, NULL
FROM t WHERE is_q3 AND NOT is_billing
UNION ALL
SELECT 'q3', '3분기 실제', ROUND(AVG(rating), 2),
       COUNT(*), COUNT(*) FILTER (WHERE is_billing),
       COUNT(*) FILTER (WHERE rating = 1),
       COUNT(*) FILTER (WHERE rating = 1 AND is_billing),
       ROUND(COUNT(*) FILTER (WHERE rating = 1 AND is_billing) * 100.0 / COUNT(*) FILTER (WHERE rating = 1), 1)
FROM t WHERE is_q3;
