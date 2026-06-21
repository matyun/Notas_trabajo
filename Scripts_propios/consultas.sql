INSERT INTO metrics_postal_messages_hourly
  (hour, mail_type, status, total)
SELECT
  DATE_FORMAT(
    FROM_UNIXTIME(m.timestamp), 
    '%Y-%m-%d %H:00:00'
  ) AS hour, --evaluar si por día es mejor para no aumentar tanto los datos.
  m.subject AS mail_type, --cambiar a m.tag AS mail_tag
  m.status,
  COUNT(*) AS total
FROM messages m
WHERE m.id > 0
  AND m.status <> 'processed'
GROUP BY
  DATE_FORMAT(
    FROM_UNIXTIME(m.timestamp),
    '%Y-%m-%d %H:00:00'
  ),
  m.subject,
  m.status
ON DUPLICATE KEY UPDATE
  total = total + VALUES(total);
