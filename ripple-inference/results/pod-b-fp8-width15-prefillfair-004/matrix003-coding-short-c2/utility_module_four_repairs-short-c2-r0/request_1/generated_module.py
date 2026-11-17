def window_sums(values, width):
    if width > len(values):
        return []
    return [sum(values[i:i + width]) for i in range(len(values) - width + 1)]

def balances(rows):
    totals = {}
    for row in rows:
        account = row[0]
        delta = row[1]
        if account in totals:
            totals[account] = totals[account] + delta
        else:
            totals[account] = delta
    return [[account, totals[account]] for account in sorted(totals) if totals[account] != 0]

def lru_misses(capacity, requests):
    if capacity == 0:
        return len(requests)
    cache = []
    misses = 0
    for request in requests:
        if request in cache:
            idx = 0
            while idx < len(cache) and cache[idx] != request:
                idx = idx + 1
            cache = cache[:idx] + cache[idx + 1:] + [request]
        else:
            misses = misses + 1
            if len(cache) >= capacity:
                cache = cache[1:]
            cache = cache + [request]
    return misses

def reconcile(events):
    best_ts = {}
    best_val = {}
    for row in events:
        key = row[0]
        ts = row[1]
        val = row[2]
        if key not in best_ts or ts >= best_ts[key]:
            best_ts[key] = ts
            best_val[key] = val
    return [[key, best_val[key]] for key in sorted(best_val) if best_val[key] is not None]