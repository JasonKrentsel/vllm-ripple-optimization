def lru_misses(capacity, requests):
    cache = []
    misses = 0
    for item in requests:
        if item in cache:
            cache = [x for x in cache if x != item] + [item]
        else:
            misses += 1
            if capacity == 0:
                continue
            if len(cache) >= capacity:
                cache = cache[1:] + [item]
            else:
                cache = cache + [item]
    return misses
