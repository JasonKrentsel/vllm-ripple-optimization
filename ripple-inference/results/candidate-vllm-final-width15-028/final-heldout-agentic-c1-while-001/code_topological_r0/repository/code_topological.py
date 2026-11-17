def topological_order(n, edges):
    indeg = [0] * n
    adj = [[] for _ in range(n)]
    for e in edges:
        f = e[0]
        t = e[1]
        indeg[t] = indeg[t] + 1
        adj[f] = adj[f] + [t]
    result = []
    used = [False] * n
    for _ in range(n):
        pick = -1
        i = 0
        while i < n:
            if (not used[i]) and indeg[i] == 0:
                pick = i
                break
            i = i + 1
        if pick == -1:
            return []
        used[pick] = True
        result = result + [pick]
        for v in adj[pick]:
            indeg[v] = indeg[v] - 1
    return result
