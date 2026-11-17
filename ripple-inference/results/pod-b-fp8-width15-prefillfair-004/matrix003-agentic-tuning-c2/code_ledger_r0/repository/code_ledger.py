def balances(rows):
    totals = {}
    for row in rows:
        account = row[0]
        delta = row[1]
        if account in totals:
            totals[account] = totals[account] + delta
        else:
            totals[account] = delta
    result = []
    for account in sorted(totals):
        if totals[account] != 0:
            result = result + [[account, totals[account]]]
    return result
