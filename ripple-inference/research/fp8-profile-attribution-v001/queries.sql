-- Open with SQLite read-only mode. These queries do not infer tensor shapes.
-- 1. Discover graph families; IDs from007/008 are not portable.
SELECT k.graphId, COUNT(*) AS kernel_events,
       COUNT(DISTINCT k.correlationId) AS launch_correlations,
       SUM(k.end-k.start)/1e6 AS summed_kernel_ms,
       SUM(CASE WHEN s.value LIKE '%float_e2m1_t%' THEN 1 ELSE 0 END) AS fp4_typed,
       SUM(CASE WHEN s.value LIKE '%float_e4m3_t%' THEN 1 ELSE 0 END) AS fp8_typed
FROM CUPTI_ACTIVITY_KIND_KERNEL k JOIN StringIds s ON s.id=k.demangledName
WHERE k.graphId IS NOT NULL GROUP BY k.graphId;

-- 2. Actual tensor shapes are not columns here; graphNodeId/grid/block are.
PRAGMA table_info(CUPTI_ACTIVITY_KIND_KERNEL);

-- 3. Replace :draft_graph and :launch_correlation with observed values.
-- Five context QKV calls must be distinguished from earlier aux-FC and later
-- query/MLP/conv projections by the complete source-consistent event sequence.
SELECT k.graphNodeId, k.start, k.end-k.start AS duration_ns,
       k.gridX,k.gridY,k.gridZ,k.blockX,k.blockY,k.blockZ,s.value
FROM CUPTI_ACTIVITY_KIND_KERNEL k JOIN StringIds s ON s.id=k.demangledName
WHERE k.graphId=:draft_graph AND k.correlationId=:launch_correlation
ORDER BY k.start,k.end;

-- 4. Aggregate only manually identified node IDs within this capture.
-- Bind node IDs after inspecting query3; expand the IN list to all five.
SELECT k.graphNodeId,COUNT(*) AS occurrences,
       AVG(k.end-k.start)/1e3 AS mean_us,SUM(k.end-k.start)/1e6 AS sum_ms
FROM CUPTI_ACTIVITY_KIND_KERNEL k
WHERE k.graphId=:draft_graph
  AND k.graphNodeId IN (:context_qkv0,:context_qkv1,:context_qkv2,
                       :context_qkv3,:context_qkv4)
GROUP BY k.graphNodeId;

-- 5. Complete-cycle window from the observed target graph, excluding the final
-- partial cycle. Clip selected context-node intervals to these same bounds
-- before union/sum; do not divide16 launches' work by15 cycles' wall time.
WITH starts AS (
  SELECT MIN(start) AS gpu_start
  FROM CUPTI_ACTIVITY_KIND_KERNEL
  WHERE graphId=:target_graph
  GROUP BY globalPid,correlationId
)
SELECT MIN(gpu_start) AS window_start_ns,MAX(gpu_start) AS window_end_ns,
       MAX(gpu_start)-MIN(gpu_start) AS window_ns,COUNT(*)-1 AS complete_cycles
FROM starts;
