def balances(rows):
    result = []
    for account, delta in rows:
        found = False
        for entry in result:
            if entry[0] == account:
                entry[1] += delta
                found = True
                break
        if not found:
            result = result + [[account, delta]]
    result = [entry for entry in result if entry[1] != 0]
    return sorted(result)
