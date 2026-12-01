CREATE TABLE newzl.v_hsj_stock_hq_basic AS
SELECT CAST(mktcode AS INTEGER) AS mktcode, tgtcode, bizdate,
       CAST(NULLIF(closePx, '') AS DECIMAL(25, 4)) / 10000 AS closePrice
FROM read_csv(?, header=true, all_varchar=true)
WHERE bizdate IN ('2026-04-13', '2026-04-14')
