-- Purpose: Deep dive. How does the CX team answer promotion complaints?
-- If the same sentence repeats, the cause is known but not prevented before purchase.
WITH replies AS (
    SELECT r.reply_content
    FROM reviews r
    JOIN review_labels l USING (review_id)
    WHERE r.app_name = 'FLO' AND l.category = 'billing'
      AND (r.content LIKE '%100원%' OR r.content LIKE '%100 원%')
      AND r.reply_content IS NOT NULL
),
top_reply AS (
    SELECT reply_content, COUNT(*) AS n
    FROM replies
    GROUP BY reply_content
    ORDER BY n DESC
    LIMIT 1
)
SELECT
    (SELECT COUNT(*) FROM replies)                                                     AS replies,
    (SELECT COUNT(*) FROM replies WHERE regexp_matches(reply_content, '(고객센터|채팅상담)')) AS to_support_chat,
    (SELECT COUNT(*) FROM replies WHERE regexp_matches(reply_content, '구글 인앱'))       AS google_inapp_sentence,
    -- FAQ 280 already lists the promo conditions; does any reply point to it?
    (SELECT COUNT(*) FROM replies WHERE regexp_matches(reply_content, '(FAQ|자주 묻는|https?://)')) AS links_faq,
    (SELECT n FROM top_reply)                                                          AS top_reply_count,
    (SELECT reply_content FROM top_reply)                                              AS top_reply;
