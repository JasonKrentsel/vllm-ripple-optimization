def topological_order(n, edges):
    adj = [[] for _ in range(n)]
    indeg = [0] * n
    for e in edges:
        u = e[0]
        v = e[1]
        adj[u] = adj[u] + [v]
        indeg[v] = indeg[v] + 1
    result = []
    remaining = n
    while remaining > 0:
        chosen = -1
        for i in range(n):
            if indeg[i] == 0:
                chosen = i
                break
        if chosen == -1:
            return []
        indeg[chosen] = -1
        result = result + [chosen]
        remaining = remaining - 1
        for v in adj[chosen]:
            indeg[v] = indeg[v] - 1
    return result
