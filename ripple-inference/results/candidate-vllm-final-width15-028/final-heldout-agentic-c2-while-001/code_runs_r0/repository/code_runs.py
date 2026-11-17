def encode_runs(values):
    result = []
    i = 0
    n = len(values)
    while i < n:
        j = i + 1
        while j < n and values[j] == values[i]:
            j += 1
        result = result + [[values[i], j - i]]
        i = j
    return result
