def reconcile(events):
    best = {}
    for row in events:
        key = row[0]
        ts = row[1]
        if key not in best or ts >= best[key][0]:
            best[key] = [ts, row[2]]
    result = []
    for key in sorted(best):
        value = best[key][1]
        if value is not None:
            result = result + [[key, value]]
    return result
