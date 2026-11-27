-- Purpose: Detect incident days (negative-review spikes) and check reply speed on those days.
-- A day is an incident when it has >= 4 negative reviews (heuristic; FLO averages ~0.5/calendar day,
-- ~1 on days with any review). Most incident days have only 4-8 reviews, so their medians are noisy.
WITH daily AS (
    SELECT
        r.created_at::DATE                                            AS day,
        COUNT(*) FILTER (WHERE l.sentiment = 'negative')              AS negative_reviews,
        MODE(l.category) FILTER (WHERE l.sentiment = 'negative')      AS top_category,
        MEDIAN(DATE_DIFF('minute', r.created_at, r.replied_at) / 60.0) AS median_reply_hours
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE r.app_name = 'FLO'
    GROUP BY day
),
normal AS (
    SELECT MEDIAN(median_reply_hours) AS normal_reply_hours
    FROM daily
    WHERE negative_reviews < 4
)
SELECT
    d.day,
    d.negative_reviews,
    d.top_category,
    ROUND(d.median_reply_hours, 1)                           AS median_reply_hours,
    ROUND(n.normal_reply_hours, 1)                           AS normal_day_reply_hours,
    ROUND(d.median_reply_hours / n.normal_reply_hours, 1)    AS times_slower
FROM daily d
CROSS JOIN normal n
WHERE d.negative_reviews >= 4
ORDER BY d.negative_reviews DESC, d.day;
