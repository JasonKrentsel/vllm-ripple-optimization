def reconcile(events):
    best = {}
    for row in events:
        key = row[0]
        if key not in best or row[1] >= best[key][0]:
            best[key] = [row[1], row[2]]
    return sorted(
        [[key, best[key][1]] for key in best if best[key][1] is not None],
        key=lambda pair: pair[0],
    )