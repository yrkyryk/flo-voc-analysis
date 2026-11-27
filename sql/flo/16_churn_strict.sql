-- Purpose: Robustness check for the churn finding. The churn_signal label counts "해지"
-- (cancelling the subscription), so billing reviews that only ask how to cancel are flagged too.
-- Keep only churn reviews that also say they are leaving the app (delete, quit, switch apps)
-- and see whether billing still leads. Keyword-based, so treat as an approximation.
WITH t AS (
    SELECT
        l.category,
        l.churn_signal,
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
    category,
    COUNT(*)                                                                   AS reviews,
    COUNT(*) FILTER (WHERE churn_signal)                                       AS churn_signal,
    COUNT(*) FILTER (WHERE churn_signal AND says_leaving)                      AS leaving_app,
    ROUND(COUNT(*) FILTER (WHERE churn_signal AND says_leaving) * 100.0 / COUNT(*), 1) AS leaving_rate_pct,
    ROUND(COUNT(*) FILTER (WHERE churn_signal AND says_leaving) * 100.0
          / SUM(COUNT(*) FILTER (WHERE churn_signal AND says_leaving)) OVER (), 1) AS share_of_leaving_pct,
    ROUND(SUM(COUNT(*) FILTER (WHERE churn_signal AND says_leaving)) OVER () * 100.0
          / SUM(COUNT(*)) OVER (), 1)                                          AS overall_leaving_rate_pct
FROM t
GROUP BY category
ORDER BY leaving_app DESC, category;
