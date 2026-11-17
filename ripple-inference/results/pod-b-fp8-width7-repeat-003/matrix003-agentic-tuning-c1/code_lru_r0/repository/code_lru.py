def lru_misses(capacity, requests):
    cache = []
    misses = 0
    for request in requests:
        if request in cache:
            i = [j for j, item in enumerate(cache) if item == request][0]
            cache = cache[:i] + cache[i + 1:] + [request]
        else:
            misses += 1
            if capacity > 0:
                if len(cache) >= capacity:
                    cache = cache[1:]
                cache = cache + [request]
    return misses
