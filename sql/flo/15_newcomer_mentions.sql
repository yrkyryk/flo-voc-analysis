-- Purpose: Rival hypothesis check. If the promo pulled in new users whose expectations differed,
-- Q3 reviews would say "first time" / "moved from another app" more often than before.
WITH t AS (
    SELECT
        CASE WHEN created_at >= DATE '2026-10-01' THEN 'q4'
             WHEN created_at >= DATE '2026-07-01' THEN 'q3'
             ELSE 'base' END                                                        AS period,
        regexp_matches(content, '(넘어|옮기|옮겨|갈아타|처음 써|처음 사용|처음으로|새로 가입|신규)') AS newcomer
    FROM reviews
    WHERE app_name = 'FLO'
)
SELECT
    period,
    COUNT(*)                                                    AS reviews,
    COUNT(*) FILTER (WHERE newcomer)                            AS newcomer_reviews,
    ROUND(COUNT(*) FILTER (WHERE newcomer) * 100.0 / COUNT(*), 1) AS newcomer_pct
FROM t
GROUP BY period
ORDER BY period;
