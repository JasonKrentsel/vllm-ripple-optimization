def window_sums(values, width):
    if width <= 0 or width > len(values):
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
        if totals[account] != 0:
            result = result + [[account, totals[account]]]
    return sorted(result)

def lru_misses(capacity, requests):
    cache = []
    misses = 0
    for request in requests:
        if capacity == 0:
            misses = misses + 1
            continue
        found = False
        idx = 0
        for i in range(len(cache)):
            if cache[i] == request:
                found = True
                idx = i
                break
        if found:
            cache = cache[:idx] + cache[idx + 1:] + [request]
        else:
            misses = misses + 1
            if len(cache) >= capacity:
                cache = cache[1:] + [request]
            else:
                cache = cache + [request]
    return misses

def reconcile(events):
    best = {}
    for row in events:
        key = row[0]
        timestamp = row[1]
        value = row[2]
        if key in best:
            if timestamp >= best[key][0]:
                best[key] = [timestamp, value]
        else:
            best[key] = [timestamp, value]
    result = []
    for key in best:
        if best[key][1] is not None:
            result = result + [[key, best[key][1]]]
    return sorted(result)