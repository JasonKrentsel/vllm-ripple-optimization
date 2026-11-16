def window_sums(values, width):
    return [sum(values[i:i + width]) for i in range(len(values))]
