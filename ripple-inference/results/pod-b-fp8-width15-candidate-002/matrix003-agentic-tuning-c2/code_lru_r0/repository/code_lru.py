def lru_misses(capacity, requests):
    cache = []
    misses = 0
    for item in requests:
        pos = -1
        for i in range(len(cache)):
            if cache[i] == item:
                pos = i
                break
        if pos >= 0:
            cache = [item] + cache[:pos] + cache[pos + 1:]
        else:
            misses += 1
            if capacity > 0:
                cache = [item] + cache
                if len(cache) > capacity:
                    cache = cache[:capacity]
    return misses
