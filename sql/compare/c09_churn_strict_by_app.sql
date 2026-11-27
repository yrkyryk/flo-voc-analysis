-- Purpose: Strict version of c03_churn_by_app.sql. Keep only churn reviews that also say they are
-- leaving the app (delete, quit, switch apps), using the keywords of sql/flo/16_churn_strict.sql.
-- A review naming its own app (멜론 in a Melon review, 스포티 in a Spotify review) does not count
-- as switching. Rows with fewer than 10 reviews are dropped. Keyword-based, so an approximation.
WITH t AS (
    SELECT
        r.app_name,
        l.category,
        l.churn_signal,
        regexp_matches(
            r.content,
            '(탈퇴|삭제|지웠|지울|안 ?쓸|안 ?씀|안 ?써|못 ?쓰겠|그만 ?쓰|갈아타|갈아탈|옮기|옮겨|넘어갑|넘어감|넘어가|'
            || '다른 ?(앱|어플|곳|데)|유튜브|유뮤|지니|바이브|애플뮤직|다시는|떠나|이제 ?안|접습|접는)'
        )
        OR (r.app_name <> 'Melon'   AND r.content LIKE '%멜론%')
        OR (r.app_name <> 'Spotify' AND r.content LIKE '%스포티%') AS says_leaving
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE r.created_at >= TIMESTAMP '2026-04-28'
)
SELECT
    app_name,
    category,
    COUNT(*)                                                                    AS reviews,
    COUNT(*) FILTER (WHERE churn_signal)                                        AS churn_reviews,
    ROUND(AVG(churn_signal::INT) * 100, 1)                                      AS churn_rate_pct,
    COUNT(*) FILTER (WHERE churn_signal AND says_leaving)                       AS leaving_reviews,
    ROUND(COUNT(*) FILTER (WHERE churn_signal AND says_leaving) * 100.0 / COUNT(*), 1) AS leaving_rate_pct
FROM t
GROUP BY app_name, category
HAVING COUNT(*) >= 10
ORDER BY app_name, leaving_rate_pct DESC, category;
