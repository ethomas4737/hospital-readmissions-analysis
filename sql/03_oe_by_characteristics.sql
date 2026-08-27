/* ---------------------------------------------------------------------------
   03 - Does residual performance track hospital characteristics?
   ERR (an observed/expected ratio) summarized by ownership group, hospital
   type, and CMS star-rating band. ERR is already CMS-risk-adjusted, so these
   are residual differences.
--------------------------------------------------------------------------- */

DECLARE @dim NVARCHAR(20) = 'rating_band';   -- 'ownership_group' | 'hospital_type' | 'rating_band'

;WITH base AS (
    SELECT
        CASE @dim
            WHEN 'ownership_group' THEN ownership_group
            WHEN 'hospital_type'   THEN hospital_type
            ELSE COALESCE(rating_band, 'unrated')
        END                       AS dim_value,
        err,
        worse_than_expected,
        excess_readmissions
    FROM dbo.hospital_measure
    WHERE err IS NOT NULL
)
SELECT
    dim_value,
    COUNT(*)                                                                       AS scored_measures,
    CAST(AVG(err) AS DECIMAL(5,3))                                                  AS mean_err,
    CAST(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY err) OVER (PARTITION BY dim_value)
         AS DECIMAL(5,3))                                                          AS median_err,
    CAST(AVG(CASE WHEN worse_than_expected = 1 THEN 1.0 ELSE 0.0 END) AS DECIMAL(4,3))
                                                                                  AS pct_worse,
    CAST(SUM(CASE WHEN excess_readmissions > 0 THEN excess_readmissions END) AS INT)
                                                                                  AS total_excess_readmissions
FROM base
GROUP BY dim_value
ORDER BY median_err DESC;


/* Rollup the other direction: for each hospital, how many of its 6 measures
   came in worse than expected? (mirrors CMS "Count of READM Measures Worse") */
SELECT
    worse_measure_count,
    COUNT(*) AS n_hospitals
FROM (
    SELECT facility_id,
           SUM(CASE WHEN worse_than_expected = 1 THEN 1 ELSE 0 END) AS worse_measure_count
    FROM dbo.hospital_measure
    WHERE err IS NOT NULL
    GROUP BY facility_id
) h
GROUP BY worse_measure_count
ORDER BY worse_measure_count;
