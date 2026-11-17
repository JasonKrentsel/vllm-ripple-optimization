def balances(rows):
    totals = {}
    for row in rows:
        account = row[0]
        if account in totals:
            totals[account] = totals[account] + row[1]
        else:
            totals[account] = row[1]
    return [[account, totals[account]] for account in sorted(totals) if totals[account] != 0]
