#!/usr/bin/env python3
"""
Plot all curves in interpolated/: one panel per material, one line per
temperature, with the measured data (10, 100, 200, 300 K, from the directory
above) drawn on top and highlighted.
Writes plot_interpolated_k.svg and plot_interpolated_n.svg next to this script
(no dependencies).

Usage: python3 DATA/plot_interpolated.py [directory, default ../interpolated]
"""
import math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "interpolated")
PANELS = [("sil-x35", "0.65 MgO – 0.35 SiO2"), ("sil-x40", "0.60 MgO – 0.40 SiO2"),
          ("pyr-mg100-x50a", "MgSiO3 glass A"), ("pyr-mg100-x50b", "MgSiO3 glass B"),
          ("pyr-mg90-e10", "Mg0.9Fe0.1SiO3"), ("pyr-mg80-e20", "Mg0.8Fe0.2SiO3"),
          ("pyr-mg70-e30", "Mg0.7Fe0.3SiO3"), ("pyr-mg60-e40", "Mg0.6Fe0.4SiO3"),
          ("pyr-mg90-e10r", "Mg0.9Fe0.1SiO3, reduced"), ("pyr-mg80-e20r", "Mg0.8Fe0.2SiO3, reduced"),
          ("pyr-mg70-e30r", "Mg0.7Fe0.3SiO3, reduced"), ("pyr-mg60-e40r", "Mg0.6Fe0.4SiO3, reduced")]
MEASURED = (10, 100, 200, 300)
MEASDIR = os.path.dirname(HERE)   # measured-temperature files
LAM0, LAM1 = 30.0, 1.0e4                      # plotted wavelength range [micron]
INK, SEC, GRID, HI = "#191919", "#666666", "#e6e6e6", "#f47230"
COLD, HOT = (0x84, 0xb9, 0xf3), (0x0e, 0x3d, 0x7e)   # one-hue ramp, light = cold


def ramp(T):
    t = (T - 10) / 290.0
    return "#%02x%02x%02x" % tuple(round(a + t * (b - a)) for a, b in zip(COLD, HOT))


def load(DIR):
    data = {}
    for f in os.listdir(DIR):
        m = re.match(r"(.+)-T(\d+)K-Demyk2022\.lnk$", f)
        if not m:
            continue
        rows = [l.split() for l in open(os.path.join(DIR, f)) if not l.startswith("#")][1:]
        pts = [(float(a), float(b), float(c)) for a, b, c in rows if LAM0 <= float(a) <= LAM1]
        # thin the curve, but keep every point around the 80 micron seam
        pts = [p for i, p in enumerate(pts) if i % 5 == 0 or 76 < p[0] < 84 or i == len(pts) - 1]
        data.setdefault(m.group(1), {})[int(m.group(2))] = pts
    return data


def figure(data, meas, col, ylabel, title, y0, y1, logy, yticks, out):
    PW, PH, GX, GY = 250, 170, 22, 46            # panel size and gaps
    L, T0 = 64, 104
    W, H = L + 4 * PW + 3 * GX + 34, T0 + 3 * PH + 2 * GY + 52
    fy = (lambda v: math.log10(v)) if logy else (lambda v: v)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
         f'font-family="Helvetica,Arial,sans-serif">', f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         f'<text x="{L}" y="28" font-size="16" font-weight="bold" fill="{INK}">{title}</text>',
         f'<text x="{L}" y="48" font-size="12" fill="{SEC}">Demyk et al. 2022 amorphous silicates, files in '
         f'interpolated/: 59 temperatures per material, 10 to 300 K in steps of 5 K. '
         f'Temperature dependence only at 80 µm and longer.</text>',
         '<defs><linearGradient id="g"><stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/>'
         '</linearGradient></defs>' % (ramp(10), ramp(300))]
    # legend
    s.append(f'<line x1="{L}" x2="{L+28}" y1="72" y2="72" stroke="{HI}" stroke-width="2.4"/>')
    s.append(f'<text x="{L+36}" y="76" font-size="12" fill="{INK}">measured data: 10, 100, 200, 300 K (labelled at the right edge)</text>')
    gx = L + 560
    s.append(f'<text x="{gx-36}" y="76" font-size="12" fill="{INK}" text-anchor="end">interpolated:</text>')
    s.append(f'<text x="{gx-6}" y="76" font-size="11" fill="{SEC}" text-anchor="end">10 K</text>')
    s.append(f'<rect x="{gx}" y="67" width="150" height="10" fill="url(#g)"/>')
    s.append(f'<text x="{gx+156}" y="76" font-size="11" fill="{SEC}">300 K</text>')
    for ip, (key, comp) in enumerate(PANELS):
        r, c = divmod(ip, 4)
        x0, yt = L + c * (PW + GX), T0 + r * (PH + GY)
        px = lambda lam: x0 + (math.log10(lam) - math.log10(LAM0)) / (math.log10(LAM1) - math.log10(LAM0)) * PW
        py = lambda v: yt + PH - (fy(v) - fy(y0)) / (fy(y1) - fy(y0)) * PH
        s.append(f'<text x="{x0}" y="{yt-8}" font-size="12" fill="{INK}"><tspan font-weight="bold">{key}</tspan>'
                 f'<tspan fill="{SEC}">  {comp}</tspan></text>')
        for lam, lab in ((100, "100"), (1000, "1000"), (10000, "10⁴")):
            s.append(f'<line x1="{px(lam):.1f}" x2="{px(lam):.1f}" y1="{yt}" y2="{yt+PH}" stroke="{GRID}"/>')
            if r == 2:
                s.append(f'<text x="{px(lam):.1f}" y="{yt+PH+16}" font-size="11" fill="{SEC}" '
                         f'text-anchor="{"end" if lam == 10000 else "middle"}">{lab}</text>')
        for v, lab in yticks:
            s.append(f'<line x1="{x0}" x2="{x0+PW}" y1="{py(v):.1f}" y2="{py(v):.1f}" stroke="{GRID}"/>')
            if c == 0:
                s.append(f'<text x="{x0-6}" y="{py(v)+4:.1f}" font-size="11" fill="{SEC}" text-anchor="end">{lab}</text>')
        s.append(f'<line x1="{px(80):.1f}" x2="{px(80):.1f}" y1="{yt}" y2="{yt+PH}" stroke="{SEC}" '
                 f'stroke-width="0.8" stroke-dasharray="2 3"/>')
        if ip == 0:
            s.append(f'<text x="{px(80)+4:.1f}" y="{yt+PH-6}" font-size="10" fill="{SEC}">80 µm</text>')
        clip = lambda v: min(max(v, y0), y1)
        path = lambda pts: "M" + " L".join(f"{px(p[0]):.1f},{py(clip(p[col])):.1f}" for p in pts)
        curves = data[key]
        for T in sorted(curves):
            if True:
                s.append(f'<path d="{path(curves[T])}" fill="none" stroke="{ramp(T)}" stroke-width="0.7"/>')
        ends = []
        for T in MEASURED:
            pts = meas[key][T]
            s.append(f'<path d="{path(pts)}" fill="none" stroke="#ffffff" stroke-width="3.6" stroke-linejoin="round"/>')
            s.append(f'<path d="{path(pts)}" fill="none" stroke="{HI}" stroke-width="1.8" stroke-linejoin="round"/>')
            ends.append([py(clip(pts[-1][col])), T])
        ends.sort()
        for i in range(1, len(ends)):                    # keep the end labels apart
            ends[i][0] = max(ends[i][0], ends[i - 1][0] + 10)
        shift = max(0, ends[-1][0] - (yt + PH + 2))
        for yv, T in ends:
            s.append(f'<text x="{x0+PW+3}" y="{yv-shift+3.5:.1f}" font-size="9.5" fill="{INK}">{T}</text>')
    s.append(f'<text x="{L+2*PW+1.5*GX}" y="{H-12}" font-size="12" fill="{SEC}" text-anchor="middle">wavelength  [µm]</text>')
    ym = T0 + 1.5 * PH + GY
    s.append(f'<text transform="translate(18,{ym}) rotate(-90)" font-size="12" fill="{SEC}" text-anchor="middle">{ylabel}</text>')
    s.append("</svg>")
    open(out, "w").write("\n".join(s))
    print("wrote", out)


if __name__ == "__main__":
    d, m = load(DIR), load(MEASDIR)
    assert all(len(d[k]) == 59 for k, _ in PANELS), "expected 59 temperatures per material"
    assert all(sorted(m[k]) == list(MEASURED) for k, _ in PANELS), "expected 4 measured files per material"
    figure(d, m, 2, "k  (imaginary part of the refractive index)", "Temperature series of k, 30 µm to 10 mm",
           1e-4, 3.0, True, [(1e-4, "10⁻⁴"), (1e-3, "10⁻³"), (1e-2, "10⁻²"), (1e-1, "0.1"), (1, "1")],
           os.path.join(HERE, "plot_interpolated_k.svg"))
    figure(d, m, 1, "n  (real part of the refractive index)", "Temperature series of n, 30 µm to 10 mm",
           1.6, 3.8, False, [(2.0, "2.0"), (2.5, "2.5"), (3.0, "3.0"), (3.5, "3.5")],
           os.path.join(HERE, "plot_interpolated_n.svg"))
