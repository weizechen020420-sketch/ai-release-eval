"""Render the review-capacity experiment directly from the measured operating points."""

from xml.sax.saxutils import escape


def render(data):
    """Plot unique test outcomes and a fixed, illustrative slice of the grid."""
    rows = [p for p in data["points"] if p["price"] == 1 and "test" in p]
    selected = {p["model"]: p for p in rows if p["cap_pct"] == 45}
    if set(selected) != {"word_gated", "hybrid_gated"}:
        raise ValueError("the 45% budget and unit review price are required")
    labels = {"word_gated": "Word", "hybrid_gated": "Hybrid"}
    inks = {"word_gated": "#275fba", "hybrid_gated": "#b54c17"}
    text = "#172e46"
    muted = "#486177"
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 454" '
           'role="img" aria-labelledby="title desc">',
           '<title id="title">Selective routing under limited review capacity</title>',
           '<desc id="desc">Each point is a frozen gate evaluated on the test set. '
           'Manual work can exceed the budget even when the validation gate meets it.</desc>',
           '<rect width="960" height="454" rx="16" fill="#f5f8fc"/>',
           '<g font-family="Arial, Helvetica, sans-serif">']

    def label(x, y, string, size=16, color=muted, align="start", weight=400):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" '
                   f'font-weight="{weight}" fill="{color}">{escape(str(string))}</text>')

    def dot(name, x, y, r, title):
        color = inks[name]
        if name == "word_gated":
            element = f'circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{color}" stroke-width="2.5"'
        else:
            element = f'path d="M{x} {y-r} l{r} {r} -{r} {r} -{r} -{r} Z" fill="{color}"'
        svg.append(f'<{element}><title>{escape(title)}</title></{element.split()[0]}>')

    label(32, 42, "Will the review queue fit?", 27, text, weight=700)
    label(32, 72, f'{data["sizes"]["test"]} synthetic test tickets   /   1 point per review')
    for index, name in enumerate(labels):
        x = 685 + index * 118
        dot(name, x, 43, 6, labels[name])
        label(x + 15, 49, labels[name], 17, inks[name], weight=700)

    label(32, 113, "Error rate among automatic routes", 17, text, weight=700)
    for level in (0, 20, 40, 60, 80):
        y = 362 - level * 2.8
        svg.append(f'<path d="M82 {y} H470" stroke="#cdd9e5"/>')
        label(72, y + 5, f"{level}%", 14, align="end")
    for level in (0, 25, 50, 75, 100):
        label(82 + 3.88 * level, 386, f"{level}%", 14, align="middle")
    label(276, 418, "Share routed automatically", 16, text, align="middle")
    seen = set()
    for p in rows:
        t, name = p["test"], p["model"]
        key = name, t["coverage"], t["risk"]
        if t["risk"] is None or key in seen:
            continue
        seen.add(key)
        x = round(82 + 388 * t["coverage"], 2)
        y = round(362 - 280 * t["risk"], 2)
        summary = f'{labels[name]} · {t["coverage"]:.1%} routed, {t["risk"]:.1%} wrong'
        dot(name, x, y, 6 if name == "word_gated" else 4.5, summary)

    svg.append('<rect x="515" y="95" width="418" height="336" rx="13" fill="white"/>')
    label(541, 128, "At a 45% review budget", 20, text, weight=700)
    limit = selected["hybrid_gated"]["test_slots"]
    label(541, 156, f"Capacity on test · {limit} reviews")
    for j, name in enumerate(labels):
        p = selected[name]
        t = p["test"]
        y = 198 + j * 118
        label(541, y, labels[name], 18, inks[name], weight=700)
        value = f'{t["review"]} reviews'
        if p["excess_reviews"]:
            value += f'   (+{p["excess_reviews"]} over)'
        label(907, y, value, 17, text, "end", 700)
        width = 366 * t["review"] / data["sizes"]["test"]
        edge = 541 + 366 * limit / data["sizes"]["test"]
        svg.append(f'<rect x="541" y="{y+14}" width="366" height="14" rx="3" fill="#e7edf5"/>')
        svg.append(f'<rect x="541" y="{y+14}" width="{width:.2f}" height="14" rx="3" fill="{inks[name]}"/>')
        svg.append(f'<path d="M{edge:.2f} {y+7} v29" stroke="{text}" stroke-width="2"/>')
        count = t["wrong"] + t["unsupported"]
        label(541, y + 59, f'{count} errors / {t["routed"]} routed', 16)
        label(907, y + 59, f'{t["cost"]} points', 16, text, "end", 700)
    svg.append('</g></svg>')
    return "\n".join(svg) + "\n"
