def reconcile(events):
    best = {}
    keys = []
    for row in events:
        key = row[0]
        if key not in best:
            best[key] = row
            keys = keys + [key]
        elif row[1] >= best[key][1]:
            best[key] = row
    return [[key, best[key][2]] for key in sorted(keys) if best[key][2] is not None]
