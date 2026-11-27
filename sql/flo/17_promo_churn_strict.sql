-- Purpose: Strict churn rate for "first month 100 won" promotion reviews vs other billing reviews.
-- Same app-leaving keywords as 16_churn_strict.sql (cancel-only questions are not counted).
-- Keyword-based and the promo group is small (21 reviews), so treat as an approximation.
WITH t AS (
    SELECT
        l.category,
        l.churn_signal,
        (r.content LIKE '%100원%' OR r.content LIKE '%100 원%') AS is_promo,
        regexp_matches(
            r.content,
            '(탈퇴|삭제|지웠|지울|안 ?쓸|안 ?씀|안 ?써|못 ?쓰겠|그만 ?쓰|갈아타|갈아탈|옮기|옮겨|넘어갑|넘어감|넘어가|'
            || '다른 ?(앱|어플|곳|데)|멜론|스포티|유튜브|유뮤|지니|바이브|애플뮤직|다시는|떠나|이제 ?안|접습|접는)'
        ) AS says_leaving
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE r.app_name = 'FLO'
)
SELECT
    CASE WHEN is_promo THEN 'promo_billing' ELSE 'other_billing' END            AS segment,
    COUNT(*)                                                                    AS reviews,
    COUNT(*) FILTER (WHERE churn_signal)                                        AS churn_signal,
    ROUND(AVG(churn_signal::INT) * 100, 1)                                      AS churn_signal_pct,
    COUNT(*) FILTER (WHERE churn_signal AND says_leaving)                       AS leaving_app,
    ROUND(COUNT(*) FILTER (WHERE churn_signal AND says_leaving) * 100.0 / COUNT(*), 1) AS leaving_rate_pct,
    (SELECT ROUND(COUNT(*) FILTER (WHERE churn_signal AND says_leaving) * 100.0 / COUNT(*), 1) FROM t)
                                                                                AS overall_leaving_rate_pct
FROM t
WHERE category = 'billing'
GROUP BY is_promo
ORDER BY is_promo DESC;
