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
    result = [[account, totals[account]] for account in totals if totals[account] != 0]
    return sorted(result)

def lru_misses(capacity, requests):
    if capacity <= 0:
        misses = 0
        for item in requests:
            misses = misses + 1
        return misses
    misses = 0
    cache = []
    for item in requests:
        if item in cache:
            cache = [x for x in cache if x != item] + [item]
        else:
            misses = misses + 1
            if len(cache) >= capacity:
                cache = cache[1:]
            cache = cache + [item]
    return misses

def reconcile(events):
    best = {}
    for row in events:
        key = row[0]
        timestamp = row[1]
        value = row[2]
        if key not in best or timestamp >= best[key][0]:
            best[key] = [timestamp, value]
    result = [[key, best[key][1]] for key in best if best[key][1] is not None]
    return sorted(result)