/* ---------------------------------------------------------------------------
   Schema for the tidy analysis table produced by src/clean.py
   (data/processed/hospital_measure.csv -> one row per hospital-measure).

   T-SQL flavored (SQL Server). For SQLite/DuckDB, swap the types:
     NVARCHAR -> TEXT, BIT -> BOOLEAN/INTEGER, DATE stays DATE, FLOAT -> DOUBLE.

   Load example (SQL Server):
     BULK INSERT dbo.hospital_measure
     FROM 'hospital_measure.csv'
     WITH (FORMAT='CSV', FIRSTROW=2, FIELDTERMINATOR=',', ROWTERMINATOR='0x0a');
--------------------------------------------------------------------------- */

IF OBJECT_ID('dbo.hospital_measure', 'U') IS NOT NULL
    DROP TABLE dbo.hospital_measure;

CREATE TABLE dbo.hospital_measure (
    facility_id            NVARCHAR(10)  NOT NULL,
    facility_name          NVARCHAR(200) NULL,
    state                  CHAR(2)       NULL,
    measure_name           NVARCHAR(40)  NOT NULL,
    condition              NVARCHAR(40)  NULL,   -- Acute MI | Heart Failure | Pneumonia | COPD | CABG | Elective Hip/Knee
    n_discharges           INT           NULL,   -- NULL where CMS suppressed the count
    n_readmissions         INT           NULL,
    err                    FLOAT         NULL,   -- Excess Readmission Ratio = predicted / expected
    predicted_rate         FLOAT         NULL,   -- risk-adjusted, % scale
    expected_rate          FLOAT         NULL,
    footnote               NVARCHAR(10)  NULL,
    period_start           DATE          NULL,
    period_end             DATE          NULL,
    worse_than_expected    BIT           NULL,   -- err > 1.0
    predicted_readmissions FLOAT         NULL,
    expected_readmissions  FLOAT         NULL,
    excess_readmissions    FLOAT         NULL,   -- predicted_readmissions - expected_readmissions
    county                 NVARCHAR(100) NULL,
    hospital_type          NVARCHAR(60)  NULL,
    ownership              NVARCHAR(60)  NULL,
    ownership_group        NVARCHAR(40)  NULL,   -- Non-profit | For-profit | Government (state/local) | Federal / other
    emergency_services     BIT           NULL,
    overall_rating         INT           NULL,   -- CMS star rating 1-5, NULL if not rated
    readm_measures_worse   INT           NULL,
    rating_band            NVARCHAR(12)  NULL    -- 1-2 stars | 3 stars | 4-5 stars
);

CREATE INDEX ix_hm_facility  ON dbo.hospital_measure (facility_id);
CREATE INDEX ix_hm_condition ON dbo.hospital_measure (condition);
CREATE INDEX ix_hm_state     ON dbo.hospital_measure (state);
