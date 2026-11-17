def lru_misses(capacity, requests):
    if capacity <= 0:
        return len(requests)
    cache = []
    misses = 0
    for r in requests:
        pos = -1
        for i, item in enumerate(cache):
            if item == r:
                pos = i
                break
        if pos >= 0:
            cache = cache[:pos] + cache[pos + 1:] + [r]
        else:
            misses += 1
            if len(cache) >= capacity:
                cache = cache[1:]
            cache = cache + [r]
    return misses
