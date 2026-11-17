def reconcile(events):
    winner = {}
    best_ts = {}
    for i in range(len(events)):
        key = events[i][0]
        ts = events[i][1]
        if key not in best_ts or ts >= best_ts[key]:
            best_ts[key] = ts
            winner[key] = i
    return [[key, events[winner[key]][2]] for key in sorted(winner) if events[winner[key]][2] is not None]
