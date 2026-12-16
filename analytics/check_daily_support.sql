-- Temporary tables live only for this clickhouse-client session.
CREATE TEMPORARY TABLE sample_tickets
(
    category String,
    created_at DateTime('UTC'),
    resolved_at Nullable(DateTime('UTC'))
);

INSERT INTO sample_tickets VALUES
    ('network', '2026-12-01 09:00:00', '2026-12-01 09:30:00'),
    ('network', '2026-12-01 10:00:00', NULL),
    ('access',  '2026-12-01 11:00:00', '2026-12-01 12:00:00');

CREATE TEMPORARY TABLE sample_daily AS daily_support ENGINE = Memory;
INSERT INTO sample_daily
SELECT toDate(created_at), category, count(), count(resolved_at),
       sum(ifNull(dateDiff('second', created_at, resolved_at), 0))
FROM sample_tickets
GROUP BY toDate(created_at), category;

SELECT sum(created_count) AS created, sum(resolved_count) AS resolved,
       sum(resolution_seconds_sum) / nullIf(resolved, 0) / 60 AS average_minutes,
       throwIf(created != 3 OR resolved != 2 OR sum(resolution_seconds_sum) != 5400
               OR sumIf(created_count, category = 'network') != 2
               OR sumIf(created_count, category = 'access') != 1, 'Unexpected sample totals') AS check_result
FROM sample_daily;
