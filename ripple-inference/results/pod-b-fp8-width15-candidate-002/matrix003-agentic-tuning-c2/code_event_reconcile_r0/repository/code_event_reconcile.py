def reconcile(events):
    best = []
    for row in events:
        key, ts, val = row
        hit = False
        for i in range(len(best)):
            if best[i][0] == key:
                if ts >= best[i][1]:
                    best[i] = [key, ts, val]
                hit = True
                break
        if not hit:
            best = best + [[key, ts, val]]
    out = [[b[0], b[2]] for b in best if b[2] is not None]
    return sorted(out)
