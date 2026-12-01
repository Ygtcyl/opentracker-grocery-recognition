-- Query used by jasper/receipt.jrxml (MySQL). $P{SESSION_ID} = checkout_session.id
SELECT s.session_code, s.ended_at, s.item_count, s.total_amount,
       COALESCE(p.name, si.detected_label) AS product_name,
       SUM(si.quantity)   AS quantity,
       si.unit_price      AS unit_price,
       SUM(si.line_total) AS line_total
FROM checkout_session s
JOIN session_item si ON si.session_id = s.id
LEFT JOIN product p  ON p.id = si.product_id
WHERE s.id = $P{SESSION_ID}
GROUP BY s.id, s.session_code, s.ended_at, s.item_count, s.total_amount,
         COALESCE(p.name, si.detected_label), si.unit_price
ORDER BY MIN(si.id)
