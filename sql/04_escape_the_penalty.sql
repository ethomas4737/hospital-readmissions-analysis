/* ---------------------------------------------------------------------------
   04 - "Escape the penalty" simulation
   For every hospital-measure with ERR > 1.0 and non-suppressed counts:
   how many readmissions would the hospital need to avoid to pull its predicted
   rate down to its expected rate (ERR -> 1.0), and what Medicare payment is
   attached to those stays?

   @payment_per_readmission: average Medicare payment for a 30-day readmission
   stay. Replace with your finance team's cost-per-case. Default is illustrative.
--------------------------------------------------------------------------- */

DECLARE @payment_per_readmission MONEY = 15200;

;WITH sim AS (
    SELECT
        facility_id,
        facility_name,
        state,
        condition,
        err,
        n_discharges,
        n_readmissions,
        -- excess_readmissions = (predicted_rate - expected_rate)/100 * discharges
        CEILING(CASE WHEN excess_readmissions > 0 THEN excess_readmissions ELSE 0 END)
            AS readmissions_to_avoid
    FROM dbo.hospital_measure
    WHERE err > 1.0
      AND n_discharges IS NOT NULL
      AND excess_readmissions IS NOT NULL
)
SELECT
    facility_id,
    facility_name,
    state,
    COUNT(*)                                              AS measures_over_1,
    SUM(readmissions_to_avoid)                            AS readmissions_to_avoid,
    SUM(readmissions_to_avoid) * @payment_per_readmission AS modeled_dollars_at_stake
FROM sim
GROUP BY facility_id, facility_name, state
ORDER BY modeled_dollars_at_stake DESC
OFFSET 0 ROWS FETCH NEXT 25 ROWS ONLY;


-- where do the avoidable readmissions concentrate, program-wide?
;WITH sim AS (
    SELECT condition,
           CEILING(CASE WHEN excess_readmissions > 0 THEN excess_readmissions ELSE 0 END) AS to_avoid
    FROM dbo.hospital_measure
    WHERE err > 1.0 AND n_discharges IS NOT NULL AND excess_readmissions IS NOT NULL
)
SELECT condition,
       SUM(to_avoid)                              AS total_readmissions_to_avoid,
       SUM(to_avoid) * @payment_per_readmission   AS total_modeled_dollars
FROM sim
GROUP BY condition
ORDER BY total_readmissions_to_avoid DESC;
