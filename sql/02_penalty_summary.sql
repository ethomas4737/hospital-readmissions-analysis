/* ---------------------------------------------------------------------------
   02 - How widespread is the penalty signal?
   Share of scored hospital-measures with ERR > 1.0, by condition and by state.
--------------------------------------------------------------------------- */

-- overall + by condition
SELECT
    COALESCE(condition, 'ALL CONDITIONS')          AS condition,
    COUNT(*)                                       AS scored_measures,
    SUM(CASE WHEN worse_than_expected = 1 THEN 1 ELSE 0 END)                AS n_worse,
    CAST(AVG(CASE WHEN worse_than_expected = 1 THEN 1.0 ELSE 0.0 END) AS DECIMAL(4,3))
                                                   AS pct_worse,
    CAST(
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY err) OVER (PARTITION BY condition)
        AS DECIMAL(5,3))                           AS median_err
FROM dbo.hospital_measure
WHERE err IS NOT NULL
GROUP BY GROUPING SETS ((condition), ())
ORDER BY CASE WHEN condition IS NULL THEN 0 ELSE 1 END, pct_worse DESC;


-- hospital-level: penalized if ERR > 1.0 on at least one measure
WITH hosp AS (
    SELECT
        facility_id,
        MAX(CASE WHEN worse_than_expected = 1 THEN 1 ELSE 0 END) AS any_worse
    FROM dbo.hospital_measure
    WHERE err IS NOT NULL
    GROUP BY facility_id
)
SELECT
    COUNT(*)                                                  AS hospitals_scored,
    SUM(any_worse)                                            AS hospitals_any_worse,
    CAST(AVG(CAST(any_worse AS DECIMAL(4,3))) AS DECIMAL(4,3)) AS pct_any_worse
FROM hosp;


-- by state (>= 30 scored measures), worst 10
SELECT TOP 10
    state,
    COUNT(*)                                                            AS scored_measures,
    CAST(AVG(CASE WHEN worse_than_expected = 1 THEN 1.0 ELSE 0.0 END) AS DECIMAL(4,3))
                                                                       AS pct_worse
FROM dbo.hospital_measure
WHERE err IS NOT NULL
GROUP BY state
HAVING COUNT(*) >= 30
ORDER BY pct_worse DESC;
