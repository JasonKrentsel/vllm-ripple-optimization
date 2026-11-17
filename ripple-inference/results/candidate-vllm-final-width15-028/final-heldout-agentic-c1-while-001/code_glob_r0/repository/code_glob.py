def glob_match(value, pattern):
    n = len(value)
    m = len(pattern)
    dp = [[False] * (n + 1) for _ in range(m + 1)]
    dp[0][0] = True
    i = 1
    while i <= m:
        if pattern[i - 1] == '*':
            dp[i][0] = dp[i - 1][0]
        i += 1
    i = 1
    while i <= m:
        j = 1
        while j <= n:
            p = pattern[i - 1]
            if p == '*':
                dp[i][j] = dp[i - 1][j] or dp[i][j - 1]
            elif p == '?' or p == value[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
            j += 1
        i += 1
    return dp[m][n]
