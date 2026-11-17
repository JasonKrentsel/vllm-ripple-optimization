def window_sums(values, width):
    n = len(values)
    if width > n:
        return []
    return [sum(values[i:i + width]) for i in range(n - width + 1)]

def balances(rows):
    totals = {}
    for row in rows:
        account = row[0]
        delta = row[1]
        if account in totals:
            totals[account] = totals[account] + delta
        else:
            totals[account] = delta
    result = []
    for account in totals:
        balance = totals[account]
        if balance != 0:
            result = result + [[account, balance]]
    return sorted(result)

def lru_misses(capacity, requests):
    cache = []
    misses = 0
    for request in requests:
        if capacity == 0:
            misses = misses + 1
            continue
        if request in cache:
            cache = [item for item in cache if item != request] + [request]
        else:
            misses = misses + 1
            if len(cache) >= capacity:
                cache = cache[1:]
            cache = cache + [request]
    return misses

def reconcile(events):
    best = {}
    for row in events:
        key = row[0]
        timestamp = row[1]
        if key not in best or timestamp >= best[key][1]:
            best[key] = row
    result = []
    for key in best:
        row = best[key]
        if row[2] is not None:
            result = result + [[key, row[2]]]
    return sorted(result)