def glob_match(value, pattern):
    n = len(value)
    m = len(pattern)
    prev = [False] * (m + 1)
    prev[0] = True
    for j in range(1, m + 1):
        if pattern[j - 1] == '*':
            prev[j] = prev[j - 1]
    for i in range(1, n + 1):
        cur = [False] * (m + 1)
        for j in range(1, m + 1):
            p = pattern[j - 1]
            if p == '*':
                cur[j] = cur[j - 1] or prev[j]
            elif p == '?':
                cur[j] = prev[j - 1]
            else:
                cur[j] = prev[j - 1] and value[i - 1] == p
        prev = cur
    return prev[m]
