"""Invoice: read a field. Knob = font size in delivered pixels (the reading-acuity test)."""
from __future__ import annotations

from PIL import Image, ImageDraw

from ..common import SS, STYLES, Task, font, rng_for

NAME, KNOB = "invoice", "font_px"
LEVELS = [5, 6, 7, 8, 10, 12, 16]
EASY_HIGH = True
VENDORS = ["Sharma Traders", "Northwind Supplies", "Kaveri Electricals", "Bluegate Logistics", "Lotus Office Mart",
           "Indus Hardware Co.", "Meridian Foods", "Orbit Packaging"]
ITEMS = ["A4 paper ream", "Toner cartridge", "USB-C cable", "Desk lamp", "Stapler", "Whiteboard marker",
         "Office chair", "LAN cable 10m", "Label printer", "Notebook pack", "Ink refill", "Power strip",
         "Mouse pad", "Calculator", "File folder set", "Extension board"]


def money(x: float) -> str:
    return f"{x:,.2f}"


def make(seed: int, knob: float, style: int = 0, counterfactual: bool = False) -> Task:
    r = rng_for(seed)
    n = int(r.integers(5, 10))
    names = [str(x) for x in r.choice(ITEMS, n, replace=False)]
    qty = [int(q) for q in r.integers(1, 21, n)]
    price = [round(float(p), 2) for p in r.uniform(5, 500, n)]
    inv_no = f"INV-{int(r.integers(10000, 99999))}"
    qtype = int(r.integers(0, 3))
    target = int(r.integers(0, n))
    if counterfactual:  # change exactly the value the question depends on
        if qtype == 1:
            inv_no = f"INV-{(int(inv_no[4:]) + int(r.integers(1, 9000))) % 90000 + 10000}"
        else:
            price[target] = round(price[target] + float(r.uniform(3, 60)), 2)
    spec = {
        "vendor": str(r.choice(VENDORS)), "inv_no": inv_no,
        "date": f"{int(r.integers(1, 29)):02d}/{int(r.integers(1, 13)):02d}/2026",
        "items": [{"name": a, "qty": q, "price": p, "amount": round(q * p, 2)} for a, q, p in zip(names, qty, price)],
        "tax_rate": int(r.choice([5, 12, 18, 28])), "qtype": qtype, "target": target,
    }
    sub = round(sum(i["amount"] for i in spec["items"]), 2)
    tax = round(sub * spec["tax_rate"] / 100, 2)
    spec.update(subtotal=sub, tax=tax, total=round(sub + tax, 2))
    if qtype == 0:
        it = spec["items"][target]
        q, ans, kind, tok = f"What is the Amount for the line item '{it['name']}' on this invoice?", it["amount"], \
            "number", [money(it["amount"]), it["name"].split()[0]]
    elif qtype == 1:
        q, ans, kind, tok = "What is the invoice number?", inv_no, "text", [inv_no]
    else:
        q, ans, kind, tok = "What is the Total amount due on this invoice?", spec["total"], "number", [money(spec["total"])]
    master = render(spec, STYLES[style], int(knob))
    return Task(NAME, seed, knob, KNOB, q, ans, kind, spec, tol=0.005, ocr_tokens=tok, style=style, master=master,
                image=master.resize((master.width // SS, master.height // SS), Image.LANCZOS))


def render(spec: dict, st: dict, px: int) -> Image.Image:
    f = px * SS
    reg, bold = font(st["font"], f), font(st["font"], round(f * 1.4))
    lh = round(f * 1.6)
    cols = [0, 22, 27, 37]  # character columns: item, qty, unit price, amount
    cw = f * 0.62
    W = round(cw * 50) + 2 * f * 2
    rows = len(spec["items"])
    H = lh * (rows + 9) + f * 2
    img = Image.new("RGB", (W, H), st["paper"])
    d = ImageDraw.Draw(img)
    x0, y = f * 2, f * 2
    d.text((x0, y), spec["vendor"], font=bold, fill=st["ink"]); y += round(lh * 1.6)
    d.text((x0, y), f"Invoice No: {spec['inv_no']}", font=reg, fill=st["ink"])
    d.text((x0 + cw * 30, y), f"Date: {spec['date']}", font=reg, fill=st["ink"]); y += lh * 2
    for c, h in zip(cols, ["Item", "Qty", "Unit Price", "Amount (INR)"]):
        d.text((x0 + cw * c, y), h, font=reg, fill=st["ink"])
    y += lh
    d.line((x0, y - f * 0.2, W - x0, y - f * 0.2), fill=st["ink"], width=max(1, SS))
    for it in spec["items"]:
        for c, v in zip(cols, [it["name"], str(it["qty"]), money(it["price"]), money(it["amount"])]):
            d.text((x0 + cw * c, y), v, font=reg, fill=st["ink"])
        y += lh
    d.line((x0, y, W - x0, y), fill=st["ink"], width=max(1, SS)); y += lh * 0.5
    for lab, v in [("Subtotal", spec["subtotal"]), (f"GST {spec['tax_rate']}%", spec["tax"]), ("Total", spec["total"])]:
        d.text((x0 + cw * 27, y), lab, font=reg, fill=st["ink"])
        d.text((x0 + cw * 37, y), money(v), font=reg, fill=st["ink"]); y += lh
    return img


def solve2(spec: dict):
    """Independent solver: recompute from qty x price rather than stored amounts."""
    amt = [round(i["qty"] * i["price"], 2) for i in spec["items"]]
    if spec["qtype"] == 0:
        return amt[spec["target"]]
    if spec["qtype"] == 1:
        return spec["inv_no"]
    sub = round(sum(amt), 2)
    return round(sub + round(sub * spec["tax_rate"] / 100, 2), 2)
