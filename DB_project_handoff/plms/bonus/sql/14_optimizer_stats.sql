-- PLMS 14_optimizer_stats.sql: gather catalog statistics and histograms for Oracle's Cost-Based Optimizer (Elmasri chapter 19: catalog information, histograms).
-- Run as PARKING at the end of rebuild.sh after sample data, indexes, views and packages are created.
BEGIN
  DBMS_STATS.GATHER_SCHEMA_STATS(
    ownname          => 'PARKING',
    estimate_percent => DBMS_STATS.AUTO_SAMPLE_SIZE,
    method_opt       => 'FOR ALL COLUMNS SIZE AUTO',      -- AUTO builds a histogram only on columns that queries have used
    cascade          => TRUE
  );
  -- the payment method is uneven (card 443 of 860 payments): ask for its histogram explicitly, so it does not depend on earlier queries
  DBMS_STATS.GATHER_TABLE_STATS(
    ownname          => 'PARKING',
    tabname          => 'PAYMENT',
    estimate_percent => DBMS_STATS.AUTO_SAMPLE_SIZE,
    method_opt       => 'FOR ALL COLUMNS SIZE AUTO FOR COLUMNS SIZE 254 PAYMENT_METHOD',
    cascade          => TRUE
  );
END;
/
