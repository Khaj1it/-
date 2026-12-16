CREATE TABLE IF NOT EXISTS daily_support
(
    day Date,
    category String,
    created_count UInt64,
    resolved_count UInt64,
    resolution_seconds_sum UInt64
)
ENGINE = MergeTree
ORDER BY (day, category);
