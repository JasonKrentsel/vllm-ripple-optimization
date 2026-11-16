def reconcile(events):
    best = {}
    for row in events:
        key = row[0]
        if key not in best or row[1] >= best[key][1]:
            best[key] = row
    return [[key, best[key][2]] for key in sorted(best) if best[key][2] is not None]
