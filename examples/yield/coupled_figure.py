"""Builds a self-contained HTML figure (inline SVG, no scripts) from a coupled run bundle (Y + B, track C3).

Usage: python -I -X utf8 coupled_figure.py BUNDLE.json OUT.html [day day day]

Left: side view (x-z projection) of the plant on three days, fruit drawn at their coupled radius and coloured by
development stage.  Right: cumulative harvested dry matter per plant from Y (reported yield), the display harvest, and
the standing fruit dry matter.  Synthetic demonstration [E]; not a validation figure.
"""
import json
import math
import sys
from html import escape


def fruit_colour(m):
    # same ramp as the native mesh: green -> orange -> red with maturity
    def mix(a, b, t):
        t = max(0.0, min(1.0, t))
        return tuple(round(x + (y - x) * t) for x, y in zip(a, b))
    green, orange, red = (89, 167, 94), (231, 159, 54), (229, 60, 38)
    c = mix(green, orange, (m - 0.55) / 0.25) if m < 0.8 else mix(orange, red, (m - 0.8) / 0.2)
    return "rgb(%d,%d,%d)" % c


def side_view(frame, x0, y0, w, h, scale, title):
    org = frame["organs"]
    cx, base = x0 + w / 2, y0 + h - 34
    out = ['<g><rect x="%g" y="%g" width="%g" height="%g" fill="#fbfbf8" stroke="#bbb"/>' % (x0, y0, w, h)]
    out.append('<text x="%g" y="%g" font-size="13" fill="#222">%s</text>' % (x0 + 8, y0 + 18, escape(title)))

    def P(p):
        return cx + p[0] * scale, base - p[2] * scale

    for o in org:
        if o["removed"] or o["harvested"]:
            continue
        a, b = P(o["start"]), P(o["end"])
        t = o["type"]
        if t == "stem":
            out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#4d7a3a" stroke-width="%.1f"/>'
                       % (a[0], a[1], b[0], b[1], max(1.0, o["radius_m"] * scale * 2)))
        elif t in ("leaf", "cotyledon"):
            g = o["growth"]
            e = (a[0] + (b[0] - a[0]) * g, a[1] + (b[1] - a[1]) * g)
            wid = max(1.0, o["width_m"] * g * scale * 0.9)
            out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#6aa84f" stroke-opacity="0.75" '
                       'stroke-width="%.1f" stroke-linecap="round"/>' % (a[0], a[1], e[0], e[1], wid))
        elif t == "inflorescence":
            out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#7a8f3a" stroke-width="1.2"/>'
                       % (a[0], a[1], b[0], b[1]))
    for o in org:
        if o["type"] == "fruit" and not o["removed"] and not o["harvested"] and o["radius_m"] > 0:
            p = P(o["end"])
            out.append('<circle cx="%.1f" cy="%.1f" r="%.2f" fill="%s" stroke="#333" stroke-width="0.4"/>'
                       % (p[0], p[1], max(0.8, o["radius_m"] * scale), fruit_colour(o["maturity"])))
    y = frame.get("yield")
    if y:
        d = y["display"]
        t1 = "%d fruit on plant (%.0f g FW), leaf area %.2f m2" % (d["fruit_count"], d["fruit_fw_g"], d["leaf_area_m2"])
        t2 = "harvested so far (Y): %.0f g DM per plant" % y["per_plant"]["dm_har_g"]
        out.append('<text x="%g" y="%g" font-size="10.5" fill="#444">%s</text>' % (x0 + 8, y0 + h - 17, t1))
        out.append('<text x="%g" y="%g" font-size="10.5" fill="#444">%s</text>' % (x0 + 8, y0 + h - 4, t2))
    out.append("</g>")
    return "\n".join(out)


def curve(points, x0, y0, w, h, xmax, ymax, colour, dash=""):
    pts = " ".join("%.1f,%.1f" % (x0 + p[0] / xmax * w, y0 + h - p[1] / ymax * h) for p in points)
    return '<polyline fill="none" stroke="%s" stroke-width="2" %s points="%s"/>' % (
        colour, ('stroke-dasharray="%s"' % dash) if dash else "", pts)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    b = json.load(open(src, encoding="utf8"))
    frames = b["frames"]
    last = len(frames) - 1
    days = [int(x) for x in sys.argv[3:6]] if len(sys.argv) >= 6 else [60, 100, last]
    # common scale from the tallest/widest of the shown days
    ext_z = ext_x = 0.0
    for d in days:
        for o in frames[d]["organs"]:
            for p in (o["start"], o["end"]):
                ext_z = max(ext_z, p[2])
                ext_x = max(ext_x, abs(p[0]))
    panel_w, panel_h = 250, 330
    scale = min((panel_h - 70) / max(ext_z, 0.1), (panel_w / 2 - 10) / max(ext_x, 0.1))
    ys = [(f["day"], f["yield"]) for f in frames if f.get("yield")]
    xs0 = ys[0][0]
    pts_y = [(d - xs0, y["per_plant"]["dm_har_g"]) for d, y in ys]
    pts_disp = [(d - xs0, y["display"]["harvested_dm_g_cum"] or 0.0) for d, y in ys]
    pts_stand = [(d - xs0, y["per_plant"]["standing_fruit_dm_g"]) for d, y in ys]
    xmax = ys[-1][0] - xs0
    ymax = max(max(p[1] for p in pts_y), max(p[1] for p in pts_stand)) * 1.08

    W, H = 3 * panel_w + 40 + 480, 400
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" font-family="Segoe UI, Arial, sans-serif">' % (W, H)]
    for i, d in enumerate(days):
        svg.append(side_view(frames[d], 10 + i * (panel_w + 10), 30, panel_w, panel_h, scale, "Day %d" % d))
    gx, gy, gw, gh = 3 * panel_w + 90, 60, 380, 270
    svg.append('<rect x="%d" y="%d" width="%d" height="%d" fill="#fff" stroke="#bbb"/>' % (gx, gy, gw, gh))
    for k in range(5):
        v = ymax * k / 4
        yy = gy + gh - v / ymax * gh
        svg.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#eee"/>' % (gx, yy, gx + gw, yy))
        svg.append('<text x="%d" y="%.1f" font-size="10" text-anchor="end" fill="#555">%.0f</text>' % (gx - 4, yy + 3, v))
    for k in range(0, int(xmax) + 1, 20):
        xx = gx + k / xmax * gw
        svg.append('<text x="%.1f" y="%d" font-size="10" text-anchor="middle" fill="#555">%d</text>' % (xx, gy + gh + 14, k))
    svg.append(curve(pts_y, gx, gy, gw, gh, xmax, ymax, "#b3261e"))
    svg.append(curve(pts_disp, gx, gy, gw, gh, xmax, ymax, "#1f6f8b", "5,3"))
    svg.append(curve(pts_stand, gx, gy, gw, gh, xmax, ymax, "#7a8f3a"))
    svg.append('<text x="%d" y="%d" font-size="13" fill="#222">Dry matter per plant (g) vs days since Y start (architecture day %d)</text>'
               % (gx, gy - 12, xs0))
    ly = gy + gh + 40
    for i, (col, dash, lab) in enumerate([("#b3261e", "", "cumulative harvested DM, Y (reported yield)"),
                                          ("#1f6f8b", "5,3", "cumulative DM of picked display fruit"),
                                          ("#7a8f3a", "", "standing fruit DM on the plant")]):
        svg.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="2" %s/>'
                   % (gx, ly + i * 14 - 4, gx + 26, ly + i * 14 - 4, col, ('stroke-dasharray="%s"' % dash) if dash else ""))
        svg.append('<text x="%d" y="%d" font-size="11" fill="#333">%s</text>' % (gx + 32, ly + i * 14, lab))
    svg.append("</svg>")
    fin = frames[last]["yield"]
    n = fin["n_plants_m2"]
    html = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Coupled Y + B tomato run</title>",
            "<style>body{font:14px Segoe UI,Arial,sans-serif;margin:18px;color:#222}table{border-collapse:collapse}"
            "td,th{border:1px solid #ccc;padding:3px 9px;text-align:right}th{background:#f3f3ee}</style></head><body>",
            "<h2>Coupled Vanthoor yield model Y + botanical tomato architecture</h2>",
            "<p>Synthetic demonstration [E]: spring greenhouse forcing, %.1f plants m<sup>-2</sup>. Fruit and leaf masses on the "
            "plant follow Y; trusses, fruit positions and timing come from the architecture. Not a validation case.</p>" % n,
            "".join(svg),
            "<h3>Season totals (day %d)</h3><table><tr><th></th><th>per plant</th><th>per m<sup>2</sup></th></tr>" % frames[last]["day"],
            "<tr><td>Harvested dry matter, Y (g)</td><td>%.1f</td><td>%.1f</td></tr>" % (fin["per_plant"]["dm_har_g"], fin["per_m2"]["dm_har_g"]),
            "<tr><td>Harvested fresh mass, Y (g; kg per m<sup>2</sup>)</td><td>%.0f</td><td>%.2f</td></tr>" % (fin["per_plant"]["fw_har_g"], fin["per_m2"]["fw_har_kg"]),
            "<tr><td>Display fruit picked, dry matter (g)</td><td>%.1f</td><td></td></tr>" % fin["display"]["harvested_dm_g_cum"],
            "</table><p style='color:#666'>Fresh mass = dry matter / DMC (eta_DMFM 15.95e-6 kg mg<sup>-1</sup>, Vanthoor 2011 Table 5.1, thesis p. 126) [M]. "
            "Allocation rules are design decisions [D], see docs/YIELD_COUPLING.md.</p></body></html>"]
    with open(dst, "w", encoding="utf8", newline="\n") as f:
        f.write("\n".join(html))


if __name__ == "__main__":
    main()
