-- Purpose: Praise vs complaint per topic per app, counted from every review (mention-level labels).
-- One review can praise one topic and complain about another, so both sides are counted.
-- Rates are % of the app's processed reviews in the comparison window (from 2026-04-28).
WITH base AS (
    SELECT r.app_name, d.review_id
    FROM aspect_done d
    JOIN reviews r USING (review_id)
),
totals AS (
    SELECT app_name, COUNT(*) AS reviews FROM base GROUP BY app_name
),
m AS (
    SELECT b.app_name, a.aspect,
           COUNT(DISTINCT a.review_id) FILTER (WHERE a.polarity = 'praise')    AS praise_reviews,
           COUNT(DISTINCT a.review_id) FILTER (WHERE a.polarity = 'complaint') AS complaint_reviews
    FROM base b
    JOIN review_aspects a USING (review_id)
    GROUP BY b.app_name, a.aspect
)
SELECT
    m.app_name,
    m.aspect,
    t.reviews,
    m.praise_reviews,
    m.complaint_reviews,
    ROUND(m.praise_reviews * 100.0 / t.reviews, 1)                           AS praise_pct,
    ROUND(m.complaint_reviews * 100.0 / t.reviews, 1)                        AS complaint_pct,
    ROUND((m.praise_reviews - m.complaint_reviews) * 100.0 / t.reviews, 1)   AS net_pct
FROM m
JOIN totals t USING (app_name)
ORDER BY m.app_name, m.complaint_reviews DESC;
