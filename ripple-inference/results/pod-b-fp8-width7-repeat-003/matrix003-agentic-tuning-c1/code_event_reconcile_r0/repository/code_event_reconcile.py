def reconcile(events):
    best = {}
    for row in events:
        key = row[0]
        if key not in best or row[1] >= best[key][1]:
            best[key] = row
    result = []
    for key in sorted(best):
        row = best[key]
        if row[2] is not None:
            result = result + [[key, row[2]]]
    return result
