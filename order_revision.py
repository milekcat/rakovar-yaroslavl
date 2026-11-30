"""Pure order revision calculation; no database or payment side effects."""

class RevisionError(ValueError):
    pass

def is_weight_unit(unit):
    words = str(unit).lower().strip().removeprefix('за ').strip().rstrip('.')
    return words in ('кг','kg','килограмм')


def revise_items(items, quantities):
    """Use original price snapshots; quantities are integer thousandths of a unit.
    Caller must authorize, validate inventory steps and atomically apply stock deltas.
    Gifts and fixed-price units cannot be revised here.
    """
    if not isinstance(quantities, dict) or not quantities:
        raise RevisionError("invalid_revision")
    result = []
    seen = set()
    stock_delta = {}
    for original in items:
        item = dict(original)
        pid = item["id"]
        if pid in quantities and not item.get("gift"):
            if pid in seen:
                raise RevisionError("duplicate_item")
            seen.add(pid)
            if not is_weight_unit(item.get("unit")):
                raise RevisionError("not_weight_item")
            value = quantities[pid]
            if type(value) is not int or not 1 <= value <= 50000:
                raise RevisionError("invalid_weight")
            old = item["quantity_milli"]
            reserved = item.get("reserved_milli", 0)
            if reserved not in (0, old):
                raise RevisionError("invalid_reservation")
            price = item["unit_price"]
            if type(price) is not int or price < 0:
                raise RevisionError("invalid_price")
            item.update(quantity_milli=value, quantity=value/1000,
                        line_total=(price*value+500)//1000,
                        reserved_milli=value if reserved else 0)
            if reserved:
                stock_delta[pid] = value-old
        result.append(item)
    if seen != set(quantities):
        raise RevisionError("unknown_item")
    return {"items": result, "subtotal_rub": sum(i["line_total"] for i in result),
            "stock_delta_milli": stock_delta}
