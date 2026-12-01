SELECT mktcode, tgtcode
FROM read_csv(?, header=true, all_varchar=true)
WHERE mktcode = '103' AND bizdate = '2026-04-14'
  AND CAST(NULLIF(closePx, '') AS BIGINT) > 10000
ORDER BY mktcode, tgtcode
