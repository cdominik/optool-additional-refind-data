#!/usr/bin/env python3
"""
Convert the optical constants of Demyk et al. (2022, A&A 666, A192), as exported
from SSHADE/STOPCODA (experiment zips EXPERIMENT_KD_20220331, _20220525,
_20220525_002, unpacked one directory per zip), into optool .lnk files.

Input:  <dir>/OptCte_*_extrapol/OptCte_*_extrapol.data.txt
        metadata block, then a column line and tab-separated rows
        wavelength(micron)  n  k  n_err_minus  k_err_minus  n_err_plus  k_err_plus
Output: <prefix>-<sample>-T<TTT>K-Demyk2022.lnk, e.g. pyr-mg90-e10-T010K-Demyk2022.lnk,
        sil-x35-T010K-Demyk2022.lnk (prefix: see PREFIX below)
        (# comments; "nlam rho"; "lam[um] n k"; n and k copied verbatim)

Usage (from the directory above DATA, after unpacking each zip into its own
directory, see README):
        python3 DATA/convert.py DATA/unpacked/EXPERIMENT_KD_2022* -o .

Densities, compositions and measured ranges are from Table 1 of the paper.
The densities are values ADOPTED by the authors for similar materials, not
measured on these samples.
"""
import argparse, glob, os, re, sys

# sample: (composition, density g/cm^3, measured long-wavelength limit [um])
SAMPLES = {
    "X35":  ("(0.65)MgO-(0.35)SiO2, glassy, close to Mg2SiO4", 2.7, "1000"),
    "X40":  ("(0.60)MgO-(0.40)SiO2, glassy", 2.7, "1000 (300 K), 500 (100 K and below)"),
    "X50A": ("(0.5)MgO-(0.5)SiO2, glassy, MgSiO3", 2.7, "750"),
    "X50B": ("(0.5)MgO-(0.5)SiO2, glassy, MgSiO3", 2.7, "750 (300 K), 850 (100 K), 1000 (30-10 K)"),
    "E10":  ("Mg0.9Fe0.1SiO3, sol-gel, Fe3+", 2.8, "650"),
    "E20":  ("Mg0.8Fe0.2SiO3, sol-gel, Fe3+", 2.9, "1000"),
    "E30":  ("Mg0.7Fe0.3SiO3, sol-gel, Fe3+", 3.0, "650"),
    "E40":  ("Mg0.6Fe0.4SiO3, sol-gel, Fe3+", 3.1, "750"),
    "E10R": ("Mg0.9Fe0.1SiO3, sol-gel, Fe partly reduced (Fe2+/Fe3+)", 2.8, "800"),
    "E20R": ("Mg0.8Fe0.2SiO3, sol-gel, Fe partly reduced (Fe2+/Fe3+)", 2.9, "800"),
    "E30R": ("Mg0.7Fe0.3SiO3, sol-gel, Fe partly reduced (Fe2+/Fe3+)", 3.0, "900"),
    "E40R": ("Mg0.6Fe0.4SiO3, sol-gel, Fe partly reduced (Fe2+/Fe3+)", 3.1, "850"),
}
FORMULA = {
    "X35": "(MgO)_{0.65}(SiO_{2})_{0.35}", "X40": "(MgO)_{0.60}(SiO_{2})_{0.40}",
    "X50A": "(MgO)_{0.5}(SiO_{2})_{0.5}", "X50B": "(MgO)_{0.5}(SiO_{2})_{0.5}",
    "E10": "Mg_{0.9}Fe_{0.1}SiO_{3}", "E20": "Mg_{0.8}Fe_{0.2}SiO_{3}",
    "E30": "Mg_{0.7}Fe_{0.3}SiO_{3}", "E40": "Mg_{0.6}Fe_{0.4}SiO_{3}",
}
# File name prefix: optool's pyr-mgXX convention where the stoichiometry is that
# of a pyroxene (XX = 100*Mg/(Mg+Fe)); a neutral "sil" for X35 and X40.
PREFIX = {
    "X35": "sil", "X40": "sil", "X50A": "pyr-mg100", "X50B": "pyr-mg100",
    "E10": "pyr-mg90", "E20": "pyr-mg80", "E30": "pyr-mg70", "E40": "pyr-mg60",
}
# DOIs.  Optical constants paper, and per sample family: the paper describing
# the measurements, and the SSHADE datasets of the measured mass absorption
# coefficients (MAC).  The SSHADE DOI of the optical constants is read from
# the data file itself.
DOI_OPTCONST = ("Demyk et al. 2022, A&A 666, A192", "https://doi.org/10.1051/0004-6361/202243815")
DOI_MGRICH = ("Demyk et al. 2017, A&A 600, A123", "https://doi.org/10.1051/0004-6361/201629711")
DOI_FERICH = ("Demyk et al. 2017, A&A 606, A50", "https://doi.org/10.1051/0004-6361/201730944")
MAC_DATA = {"X": "https://doi.org/10.26302/SSHADE/EXPERIMENT_KD_20170711",
            "E": "https://doi.org/10.26302/SSHADE/EXPERIMENT_KD_20170822",
            "R": "https://doi.org/10.26302/SSHADE/EXPERIMENT_KD_20170823"}
COLS = ["wavelength(micron)", "real_intensity", "imaginary_intensity",
        "real_intensity_error_minus", "imaginary_intensity_error_minus",
        "real_intensity_error_plus", "imaginary_intensity_error_plus"]


def parse_name(d):
    m = re.search(r"_(x0(\d\d[AB]?)|(E\d\dR?))_.*_(\d+)K_extrapol$", os.path.basename(d))
    if not m:
        raise ValueError(f"cannot parse sample/temperature from {d}")
    return ("X" + m.group(2)) if m.group(2) else m.group(3), int(m.group(4))


def read(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    i = next(i for i, l in enumerate(lines) if l.split("\t") == COLS)   # fails if layout differs
    meta = {}
    for l in lines[:i]:
        m = re.match(r"- (Title|DOI|Valid spectral range\(s\)|Temperature): (.*)", l)
        if m and m.group(1) not in meta:
            meta[m.group(1)] = m.group(2).strip()
    rows = []
    for l in lines[i + 1:]:
        if not l.strip():
            continue
        p = l.split()
        if len(p) != 7:
            raise ValueError(f"{path}: row with {len(p)} columns")
        rows.append((float(p[0]), float(p[1]), float(p[2]), p[1], p[2]))
    return meta, rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="+", help="extracted experiment directories")
    ap.add_argument("-o", "--outdir", default=".")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    for exp in a.dirs:
        for d in sorted(glob.glob(os.path.join(glob.escape(exp), "OptCte_*_extrapol"))):
            sample, T = parse_name(d)
            comp, rho, lfir = SAMPLES[sample]
            src = os.path.join(d, os.path.basename(d) + ".data.txt")
            meta, rows = read(src)
            if abs(float(meta["Temperature"].split()[0]) - T) > 0.5:
                raise ValueError(f"{src}: temperature in metadata {meta['Temperature']} != {T}")
            lam = [r[0] for r in rows]
            if any(b <= c for b, c in zip(lam[1:], lam)):
                raise ValueError(f"{src}: wavelengths not strictly increasing")
            if any(r[1] <= 0 or r[2] < 0 for r in rows):
                raise ValueError(f"{src}: n <= 0 or k < 0")
            out = os.path.join(a.outdir, f"{PREFIX[sample.rstrip('R')]}-{sample.lower()}-T{T:03d}K-Demyk2022.lnk")
            with open(out, "w") as f:
                f.write(f"# Amorphous silicate {sample} at T = {T} K: {comp}\n")
                f.write("# Demyk, K. et al 2022, A&A 666, A192\n")
                f.write("#\n")
                meas = DOI_MGRICH if sample[0] == "X" else DOI_FERICH
                mac = MAC_DATA["R" if sample.endswith("R") else sample[0]]
                f.write("# References and DOIs\n")
                f.write(f"#   Optical constants:  {DOI_OPTCONST[0]}\n")
                f.write(f"#                       {DOI_OPTCONST[1]}\n")
                f.write(f"#   Measurements (MAC): {meas[0]}\n")
                f.write(f"#                       {meas[1]}\n")
                f.write(f"#   Data, opt. const.:  {meta['DOI']}\n")
                f.write(f"#   Data, MAC:          {mac}\n")
                f.write("#   Database:           SSHADE/STOPCODA, https://www.sshade.eu/db/stopcoda\n")
                f.write("# SSHADE data policy: cite SSHADE, the data DOIs, and the papers.\n")
                f.write("#\n")
                f.write(f"# Source file: {os.path.basename(src)}\n")
                f.write("#\n")
                f.write(f"# Measured range: 5 - {lfir} micron.\n")
                f.write("# Outside the measured range, n and k are EXTRAPOLATED by the authors:\n")
                f.write("# k from Scott & Duley 1996 (UV) and Jaeger et al. 2003 (0.2-5.6 micron),\n")
                f.write("# a power law at long wavelengths; n from Kramers-Kronig.\n")
                f.write("# n,k were derived from the measured mass absorption coefficient assuming\n")
                f.write(f"# prolate spheroids in the Rayleigh limit with axis ratio a/b = {'1.5' if sample[0] == 'X' else '2'}.\n")
                f.write("# The density is a value adopted by the authors (Table 1), not measured.\n")
                f.write("# Converted with convert.py; n and k are copied verbatim, the error\n")
                f.write("# columns of the SSHADE files are dropped.\n")
                f.write("#\n")
                f.write(f"# Name:        Amorphous silicate {sample} {T} K\n")
                f.write("# Class:       Silicates\n")
                f.write(f"# State:       amorphous ({'glass' if sample[0] == 'X' else 'sol-gel'})\n")
                f.write(f"# Formula:     {FORMULA[sample.rstrip('R')]}\n")
                f.write(f"# Temperature: {T}\n")
                # optical constants paper, and the paper describing the measurements
                keys = ["2022A&A...666A.192D",
                        "2017A&A...600A.123D" if sample[0] == "X" else "2017A&A...606A..50D"]
                for k in keys:
                    f.write(f"# ADS-link:    https://ui.adsabs.harvard.edu/abs/{k}\n")
                for k in keys:
                    f.write(f"# BibTeX-key:  {k}\n")
                f.write("#\n")
                f.write("# lam[micron]   n   k\n")
                f.write(f"{len(rows)}  {rho}\n")
                for l, n, k, ns, ks in rows:
                    f.write(f"{l:14.7e} {ns:>9s} {ks:>12s}\n")
            i10 = min(range(len(rows)), key=lambda i: abs(lam[i] - 10))
            print(f"{out}: {len(rows)} pts, {lam[0]:g}-{lam[-1]:g} um, rho={rho}, "
                  f"n,k(10um)={rows[i10][1]:.3f},{rows[i10][2]:.3f}, k(1mm)="
                  f"{rows[min(range(len(rows)), key=lambda i: abs(lam[i] - 1000))][2]:.2e}")


if __name__ == "__main__":
    main()
