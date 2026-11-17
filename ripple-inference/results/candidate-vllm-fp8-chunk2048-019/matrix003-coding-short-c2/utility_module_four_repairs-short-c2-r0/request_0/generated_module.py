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
    result = []
    for account in totals:
        balance = totals[account]
        if balance != 0:
            result = result + [[account, balance]]
    return sorted(result)

def lru_misses(capacity, requests):
    if capacity == 0:
        misses = 0
        for request in requests:
            misses = misses + 1
        return misses
    cache = []
    misses = 0
    for request in requests:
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
        value = row[2]
        if key not in best:
            best[key] = [timestamp, value]
        else:
            if timestamp >= best[key][0]:
                best[key] = [timestamp, value]
    result = []
    for key in best:
        value = best[key][1]
        if value is not None:
            result = result + [[key, value]]
    return sorted(result)