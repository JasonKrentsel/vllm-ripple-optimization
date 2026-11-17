def lru_misses(capacity, requests):
    cache = []
    misses = 0
    for request in requests:
        if request in cache:
            cache = [item for item in cache if item != request] + [request]
        else:
            misses += 1
            if capacity > 0:
                cache = cache + [request]
                if len(cache) > capacity:
                    cache = cache[1:]
    return misses
