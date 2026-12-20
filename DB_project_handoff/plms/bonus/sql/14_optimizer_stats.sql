-- PLMS 14_optimizer_stats.sql: gather catalog statistics and histograms for Oracle's Cost-Based Optimizer (Elmasri Ch. 19 §19.3.2-19.3.3, §19.9.1).
-- Run as PARKING at the end of rebuild.sh after sample data, indexes, views and packages are created.
BEGIN
  DBMS_STATS.GATHER_SCHEMA_STATS(
    ownname          => 'PARKING',
    estimate_percent => DBMS_STATS.AUTO_SAMPLE_SIZE,
    method_opt       => 'FOR ALL COLUMNS SIZE AUTO',
    cascade          => TRUE
  );
END;
/
