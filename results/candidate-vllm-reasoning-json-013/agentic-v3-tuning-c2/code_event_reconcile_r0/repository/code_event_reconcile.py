def reconcile(events):
    best = {}
    for index, row in enumerate(events):
        key = row[0]
        timestamp = row[1]
        value = row[2]
        if key not in best:
            best[key] = [timestamp, index, value]
        else:
            current = best[key]
            if timestamp > current[0] or (timestamp == current[0] and index > current[1]):
                best[key] = [timestamp, index, value]
    result = []
    for key in sorted(best):
        entry = best[key]
        if entry[2] is not None:
            result = result + [[key, entry[2]]]
    return result
