-- Purpose: What do users praise in each app? Positive reviews, keyword themes, all collected periods.
-- Short praise ("좋아요") hits no theme, so shares are a floor, not the true mix.
WITH p AS (
    SELECT r.app_name, r.content
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE l.sentiment = 'positive'
),
t AS (
    SELECT app_name, 'free_full' AS theme, '무료·전곡 재생' AS label,
           regexp_matches(content, '(무료|광고|전곡|끝까지|풀로)') AS hit FROM p
    UNION ALL SELECT app_name, 'discovery', '추천·발견', regexp_matches(content, '(추천|알고리즘|취향|믹스|비슷한|발견)') FROM p
    UNION ALL SELECT app_name, 'playlist', '플레이리스트', regexp_matches(content, '(플레이리스트|플리|재생목록)') FROM p
    UNION ALL SELECT app_name, 'easy', '편리함', regexp_matches(content, '(편리|편해|편하|간편|쉽)') FROM p
    UNION ALL SELECT app_name, 'sound', '음질', regexp_matches(content, '(음질|고음질|무손실)') FROM p
)
SELECT app_name, theme, label, COUNT(*) AS positive_reviews, ROUND(AVG(hit::INT) * 100, 1) AS share_pct
FROM t
GROUP BY app_name, theme, label
ORDER BY app_name, theme;
