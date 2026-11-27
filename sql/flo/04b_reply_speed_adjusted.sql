-- Purpose: Recheck hypothesis 3 with rule-corrected urgency (src/urgency_rules.py).
-- Same metrics as 04_reply_speed.sql; urgency_adj replaces the raw AI urgency.
-- Requires table review_urgency_adj, created by `python -m src.urgency_rules`.
WITH replies AS (
    SELECT
        a.urgency_adj                                                      AS urgency,
        r.reply_content IS NOT NULL                                        AS replied,
        DATE_DIFF('minute', r.created_at, r.replied_at) / 60.0             AS reply_hours
    FROM reviews r
    JOIN review_urgency_adj a USING (review_id)
    WHERE r.app_name = 'FLO'
)
SELECT
    urgency,
    COUNT(*)                                                     AS reviews,
    ROUND(AVG(replied::INT) * 100, 1)                            AS reply_rate_pct,
    ROUND(MEDIAN(reply_hours) FILTER (WHERE reply_hours >= 0), 1)               AS median_hours,
    ROUND(QUANTILE_CONT(reply_hours, 0.9) FILTER (WHERE reply_hours >= 0), 1)   AS p90_hours,
    ROUND(AVG((reply_hours <= 24)::INT) FILTER (WHERE reply_hours >= 0) * 100, 1) AS within_24h_pct
FROM replies
GROUP BY urgency
ORDER BY CASE urgency WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END;
