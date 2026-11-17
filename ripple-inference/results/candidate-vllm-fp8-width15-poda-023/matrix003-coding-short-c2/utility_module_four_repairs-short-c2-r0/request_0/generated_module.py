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
    result = [[account, totals[account]] for account in totals if totals[account] != 0]
    return sorted(result)

def lru_misses(capacity, requests):
    cache = []
    misses = 0
    for request in requests:
        if capacity == 0:
            misses = misses + 1
            continue
        hit = False
        idx = 0
        for i in range(len(cache)):
            if cache[i] == request:
                hit = True
                idx = i
                break
        if hit:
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
    result = [[key, best[key][1]] for key in best if best[key][1] is not None]
    return sorted(result)