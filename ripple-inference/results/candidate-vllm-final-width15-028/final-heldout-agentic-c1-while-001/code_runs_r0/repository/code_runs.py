def encode_runs(values):
    result = []
    current = None
    count = 0
    for v in values:
        if count == 0:
            current = v
            count = 1
        elif v == current:
            count += 1
        else:
            result = result + [[current, count]]
            current = v
            count = 1
    if count > 0:
        result = result + [[current, count]]
    return result
