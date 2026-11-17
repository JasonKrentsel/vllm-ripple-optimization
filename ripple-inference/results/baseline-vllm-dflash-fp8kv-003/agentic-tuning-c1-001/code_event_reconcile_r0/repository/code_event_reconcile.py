def reconcile(events):
    return [[row[0], row[2]] for row in events if row[2] is not None]
