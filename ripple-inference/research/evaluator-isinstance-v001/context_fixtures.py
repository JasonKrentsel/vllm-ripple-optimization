"""Meaningful distributed account records and repository invoice specifications."""
import json
import random

CAP = 4096
TARGETS = {"4k": 4096, "32k": 32768, "64k": 65536, "114k": 114688}


def parameters(category, seed):
    rng = random.Random(seed)
    if category == "general":
        rows = []
        for i in range(16):
            for revision in (1, 3, 2):
                rows.append({"id": f"A{i:03d}", "revision": revision, "status": rng.choice(["active", "paused", "review"]), "quota": rng.randrange(10, 900)})
        return {"rows": rows, "ids": [f"A{i:03d}" for i in range(16)]}
    return {"catalog": {f"SKU{i:02d}": {"price": rng.randrange(80, 900), "weight": rng.randrange(1, 8)} for i in range(12)},
            "regions": {name: {"base": rng.randrange(10, 80), "unit": rng.randrange(2, 8), "free": rng.randrange(2000, 5000)} for name in ["north", "south", "west"]},
            "member_percent": rng.randrange(7, 16)}


def general_expected(seed):
    data = parameters("general", seed)
    latest = {}
    for record in data["rows"]:
        if record["id"] not in latest or record["revision"] > latest[record["id"]]["revision"]:
            latest[record["id"]] = record
    accounts = [latest[key] for key in sorted(latest)]
    return {"accounts": accounts, "total_quota": sum(row["quota"] for row in accounts)}


def messages(category, seed, background_count):
    data = parameters(category, seed)
    rng = random.Random(seed ^ 0x927A)
    if category == "general":
        records = ["ACCOUNT " + json.dumps(row, separators=(",", ":")) for row in data["rows"]]
        instruction = ("Reconcile the distributed account export below. For each requested account select its highest revision; export order is not revision order. "
                       "Return one JSON object with accounts sorted by id and total_quota. Each account must include exactly id,revision,status,quota. "
                       "total_quota sums the selected quotas. Requested IDs: " + ",".join(data["ids"]) + ". Return only the final JSON object; no Markdown.\n")
        background = ["ACCOUNT " + json.dumps({"id": f"B{i:06d}", "revision": rng.randrange(1, 8), "status": rng.choice(["active", "paused", "review"]), "quota": rng.randrange(10, 900)}, separators=(",", ":")) for i in range(background_count)]
    else:
        records = [f"FILE catalog/{key}.json\n" + json.dumps({"sku": key, **value}, separators=(",", ":")) for key, value in data["catalog"].items()]
        records += [f"FILE shipping/{name}.json\n" + json.dumps({"region": name, **value}, separators=(",", ":")) for name, value in data["regions"].items()]
        records += ["FILE policy/member.json\n" + json.dumps({"member_percent": data["member_percent"]})]
        instruction = ("Implement invoice(lines, region, member) from this repository export. Return only Python source defining invoice; no imports, attributes, decorators, or top-level executable code. "
                       "Loops including while, indexing, comprehensions and safe builtins are allowed. Do not mutate inputs. lines is a list of [sku,quantity] with nonnegative integer quantities; duplicates combine naturally. "
                       "Inputs use only SKU00 through SKU11 and regions north,south,west. Other catalog files belong to the wider repository. "
                       "Prices, weights, shipping base/unit/free threshold and member_percent are defined in their files below. "
                       "subtotal=sum(price*quantity), weight=sum(weight*quantity). Members receive discount=floor(subtotal*member_percent/100), others0. "
                       "shipping is0 if weight is0 or subtotal-discount >= region.free, else region.base + region.unit*weight. "
                       "Return exactly a dict with subtotal,discount,shipping,total where total=subtotal-discount+shipping, all integers.\n")
        background = [f"FILE catalog/AUX{i:06d}.json\n" + json.dumps({"sku": f"AUX{i:06d}", "price": rng.randrange(80, 900), "weight": rng.randrange(1, 8)}, separators=(",", ":")) for i in range(background_count)]
    # Each requested record is inserted at a separate line boundary spread over
    # the entire document, including its beginning, middle and end.
    chunks = []
    for i in range(len(records)):
        start, stop = i * background_count // len(records), (i + 1) * background_count // len(records)
        chunks.extend(background[start:stop])
        chunks.append(records[i])
    return [{"role": "user", "content": f"Independent repository/export {seed}.\n" + instruction + "BEGIN EXPORT\n" + "\n".join(chunks) + "\nEND EXPORT\nApply the requested task using the export."}]


def invoice_expected(data, lines, region, member):
    # Independent arithmetic oracle, never model-generated code.
    amounts = [data["catalog"][sku]["price"] * count for sku, count in lines]
    weights = [data["catalog"][sku]["weight"] * count for sku, count in lines]
    gross = sum(amounts)
    reduction = gross * data["member_percent"] // 100 if member else 0
    policy = data["regions"][region]
    fee = 0 if sum(weights) == 0 or gross - reduction >= policy["free"] else policy["base"] + policy["unit"] * sum(weights)
    return {"subtotal": gross, "discount": reduction, "shipping": fee, "total": gross - reduction + fee}


def code_cases(seed):
    data, rng = parameters("coding", seed), random.Random(seed ^ 0x2471)
    inputs = [([], region, member) for region in data["regions"] for member in (False, True)]
    inputs += [([[sku, 1]], region, member) for sku in data["catalog"] for region in data["regions"] for member in (False, True)]
    inputs += [([["SKU00", 0]], "north", True), ([["SKU00", 1], ["SKU00", 2]], "south", False)]
    for _ in range(16):
        lines = [[rng.choice(list(data["catalog"])), rng.randrange(10)] for _ in range(rng.randrange(1, 8))]
        inputs.append((lines, rng.choice(list(data["regions"])), rng.choice([False, True])))
    return [{"args": list(args), "expected": invoice_expected(data, *args)} for args in inputs]
