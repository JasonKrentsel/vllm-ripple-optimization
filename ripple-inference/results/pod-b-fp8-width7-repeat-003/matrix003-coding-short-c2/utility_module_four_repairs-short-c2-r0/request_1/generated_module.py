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
    for account in sorted(totals):
        balance = totals[account]
        if balance != 0:
            result = result + [[account, balance]]
    return result

def lru_misses(capacity, requests):
    misses = 0
    cache = []
    for request in requests:
        if capacity == 0:
            misses += 1
            continue
        idx = 0
        found = False
        while idx < len(cache):
            if cache[idx] == request:
                found = True
                break
            idx += 1
        if found:
            cache = cache[:idx] + cache[idx + 1:] + [request]
        else:
            misses += 1
            if len(cache) >= capacity:
                cache = cache[1:]
            cache = cache + [request]
    return misses

def reconcile(events):
    best = {}
    for row in events:
        key = row[0]
        ts = row[1]
        val = row[2]
        if key not in best or ts >= best[key][0]:
            best[key] = [ts, val]
    result = []
    for key in sorted(best):
        if best[key][1] is not None:
            result = result + [[key, best[key][1]]]
    return result