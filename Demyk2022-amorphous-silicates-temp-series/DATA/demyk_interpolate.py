#!/usr/bin/env python3
"""
Temperature interpolation of the Demyk et al. (2022, A&A 666, A192) optical
constants, following Appendix C of the paper, and output as optool .lnk files.

For 80 micron <= lambda <= 10 mm, n and k are computed from the polynomial
formulae (C.1)-(C.7) with the coefficients of Tables C.1-C.4.  Below 80 micron
the paper finds no temperature dependence, and n,k are taken from the 10 K
file of the same sample.

The paper states the formulae for lambda <= 10 mm.  From 10 mm to 10 cm (the
range of the measured-temperature files) the same long-wavelength expressions
are continued: the power law (C.2) for k, and (C.4)/(C.5) for n.  This is how
the authors extrapolated the measured files: there, k beyond 10 mm is a pure
power law whose slope equals sum_j B_j T^j to within 0.02, and n is constant.
Continued to 10 cm, the formulae agree with the measured files to 1.2% in n
and 18% in k (the same offsets as below 10 mm).

All output files are interpolations, also at the measured temperatures 10,
100, 200 and 300 K, where they differ from the measured-temperature files by
the fit error (see --validate).  With --copy-measured, the files at those
four temperatures are verbatim copies of the measured files instead.

Usage (from the directory above DATA):
  python3 DATA/demyk_interpolate.py --validate          compare with the 10/100/200/300 K files
  python3 DATA/demyk_interpolate.py -o interpolated     write files for T = 10, 15, ..., 300 K
  python3 DATA/demyk_interpolate.py -o DIR --temps 20 45.5 77   chosen temperatures
Options: --lnk DIR  directory with the measured-temperature lnk files
                    (default: the directory above this script)
"""
import argparse, math, os, re, sys

STEP = 1.2518668e-4      # scaling of log10(lambda) in (C.1), (C.3), (C.6), (C.7)
X0 = 1.7781602           # = log10(60 micron), offset in (C.1) and (C.3)
LMIN = 80.0              # start of the temperature dependence [micron]
LMAX = 1.0e5             # end of the output [micron]; the paper states the formulae up to 1e4

# ---- Table C.1: lambda_cut and A (rows: power of T, columns: power of lambda)
TABLE_A = """
X35 700
-0.121953 -1.21069e-05 3.58788e-10 -6.58218e-12 4.67800e-16
0.00265459 6.39436e-06 -3.56717e-09 6.02274e-13 -2.90468e-17
-0.000529290 -5.27210e-07 2.37585e-10 -2.35475e-14 1.17028e-18
2.65051e-05 2.44621e-08 -1.05439e-11 8.77301e-16 -5.23239e-20
-3.51532e-07 -4.39600e-10 2.11014e-13 -2.21600e-17 1.37940e-21
X40 500
-0.209020 -2.00847e-05 9.15400e-09 -9.75224e-13 2.42572e-18
0.00668272 -6.35738e-06 1.87448e-09 -1.80587e-13 3.26331e-18
-0.000988584 9.59802e-07 -2.77814e-10 2.59587e-14 -2.50312e-19
5.24272e-05 -4.89185e-08 1.47407e-11 -1.61910e-15 4.33710e-20
-8.58184e-07 8.06823e-10 -2.51998e-13 3.14248e-17 -1.22688e-21
X50A 600
-0.242087 -0.000137117 7.97991e-08 -1.96225e-11 1.22800e-15
0.00246197 -7.39531e-06 3.16079e-09 -4.97218e-13 2.59573e-17
-0.000182316 7.62682e-07 -2.66058e-10 4.00088e-14 -2.09571e-18
1.63704e-05 -2.83665e-08 6.60904e-12 -5.89712e-16 1.98529e-20
-4.39536e-07 4.35947e-10 -8.54503e-14 4.95379e-18 -4.21175e-23
X50B 650
-0.339182 -7.29662e-05 2.77285e-08 -5.07244e-12 2.15659e-16
0.00974328 7.15397e-06 -6.32309e-09 1.19790e-12 -6.44846e-17
-0.00146659 -1.20825e-06 1.23257e-09 -2.58715e-13 1.58166e-17
8.29297e-05 6.48944e-08 -6.96473e-11 1.50952e-14 -9.56299e-19
-1.45688e-06 -1.05352e-09 1.18445e-12 -2.62042e-16 1.69527e-20
E10 800
-0.227340 0.000195383 -8.34077e-08 8.87264e-12 -3.89490e-16
0.0125135 -1.56769e-05 7.16345e-09 -1.06888e-12 4.91452e-17
-0.00117512 -2.91829e-08 4.07884e-10 -6.51584e-14 3.15281e-18
5.53934e-05 2.84879e-08 -3.86775e-11 6.07355e-15 -2.81824e-19
-9.12813e-07 -5.49626e-10 7.10969e-13 -1.10690e-16 5.01930e-21
E20 800
-0.233412 1.67341e-05 2.11304e-08 -8.38879e-12 4.89454e-16
-0.000519525 5.58154e-06 -2.51737e-09 4.23944e-13 -2.17767e-17
-0.000187900 -5.04594e-07 1.12740e-10 -8.22954e-15 2.97533e-19
8.09438e-06 3.23416e-08 -7.12496e-12 4.71199e-16 -1.13154e-20
-4.59533e-08 -6.66470e-10 1.74736e-13 -1.53888e-17 4.95433e-22
E30 600
-0.217081 2.53956e-06 9.41585e-09 -5.10141e-12 3.12351e-16
0.00273654 7.35505e-07 1.20453e-10 -1.03003e-13 8.16713e-18
-0.000340049 3.56602e-08 -7.14945e-11 2.46715e-14 -1.58730e-18
1.12405e-05 3.77161e-09 3.82978e-13 -5.23170e-16 3.70018e-20
-9.81321e-08 -1.33020e-10 4.23137e-14 -2.17822e-18 3.02127e-23
E40 550
-0.164876 6.46273e-05 -9.13256e-09 -4.66734e-12 4.00926e-16
0.000919627 -1.15910e-05 6.71286e-09 -1.22710e-12 7.07783e-17
5.96465e-05 1.55389e-06 -9.68726e-10 1.87070e-13 -1.08814e-17
-3.59281e-06 -8.07070e-08 5.10517e-11 -9.61230e-15 5.47749e-19
8.93506e-08 1.34138e-09 -8.48850e-13 1.57858e-16 -8.90460e-21
E10R 800
-0.284776 6.84536e-05 6.24114e-09 -6.31142e-12 4.35156e-16
-0.000875946 -7.84760e-06 3.68212e-09 -6.74293e-13 3.87900e-17
0.000444425 3.45193e-07 -2.80505e-10 6.84448e-14 -4.31516e-18
-2.78723e-05 1.41346e-08 1.47475e-12 -1.27081e-15 1.00830e-19
5.01599e-07 -5.70982e-10 1.27045e-13 -6.71221e-18 -1.46959e-22
E20R 570
-0.191012 -1.32422e-05 4.80900e-08 -1.52537e-11 1.09666e-15
-0.0135292 2.25999e-05 -9.63083e-09 1.46679e-12 -7.50636e-17
0.00182778 -2.87862e-06 1.16985e-09 -1.68998e-13 8.27820e-18
-8.48704e-05 1.27210e-07 -5.03760e-11 7.53475e-15 -3.88715e-19
1.29591e-06 -1.84083e-09 7.16051e-13 -1.11176e-16 6.04518e-21
E30R 700
-0.222912 4.12030e-05 6.45691e-09 -5.56317e-12 3.20268e-16
-0.00750121 8.61072e-06 -3.69774e-09 5.23149e-13 -2.12664e-17
0.00101619 -1.03770e-06 3.96737e-10 -5.21719e-14 2.69455e-18
-4.52185e-05 5.16242e-08 -1.80256e-11 2.38635e-15 -1.33377e-19
6.89414e-07 -8.59942e-10 2.85543e-13 -3.72940e-17 2.09229e-21
E40R 750
-0.174407 -6.22860e-05 5.20280e-08 -1.36887e-11 7.86332e-16
-0.00538704 3.26963e-06 -9.00717e-10 4.91515e-14 4.33190e-18
0.000678700 2.04638e-07 -2.17996e-10 4.98814e-14 -2.59934e-18
-3.34451e-05 -7.11253e-09 8.90405e-12 -1.77037e-15 6.83819e-20
5.44433e-07 1.77550e-11 -8.23190e-14 1.33103e-17 -9.70346e-23
"""

# ---- Table C.2: B_0..B_8, slope of log k versus log lambda beyond lambda_cut.
# (B_5 of X35 is printed as "1.39624e-0 9" in the paper; read as 1.39624e-09.)
TABLE_B = """
X35 -1.77941 0.00382619 -0.000444882 1.60200e-05 -2.11636e-07 1.39624e-09 -4.98240e-12 9.23759e-15 -6.99977e-18
X40 -0.763913 -0.000584345 4.36954e-05 -1.35571e-06 1.82103e-08 -1.18050e-10 4.06062e-13 -7.19782e-16 5.20154e-19
X50A -0.711429 6.13839e-06 -1.21576e-05 5.52623e-07 -7.51126e-09 5.10392e-11 -1.88955e-13 3.64151e-16 -2.86281e-19
X50B -1.34416 0.00360042 -0.000415103 1.49386e-05 -1.98052e-07 1.30725e-09 -4.66199e-12 8.63537e-15 -6.53681e-18
E10 -2.10829 -0.00282659 -4.95562e-05 2.23095e-06 -2.82256e-08 1.89849e-10 -7.10639e-13 1.39156e-15 -1.11132e-18
E20 -1.79874 0.00496601 6.80127e-05 -2.79818e-06 3.73929e-08 -2.50987e-10 9.17059e-13 -1.74437e-15 1.35496e-18
E30 -1.37358 -7.61072e-05 -3.47446e-05 1.71218e-06 -2.32938e-08 1.59461e-10 -5.96980e-13 1.16400e-15 -9.24940e-19
E40 -0.865443 -0.00160168 -8.00290e-05 3.37313e-06 -4.49327e-08 3.02241e-10 -1.10943e-12 2.12127e-15 -1.65593e-18
E10R -1.05712 0.00342552 5.37581e-06 -1.29599e-08 -9.91118e-10 9.73318e-12 -4.27986e-14 9.29408e-17 -8.00080e-20
E20R -0.283288 0.000722081 -3.08444e-05 8.66218e-07 -1.08170e-08 6.80201e-11 -2.28765e-13 3.96458e-16 -2.79818e-19
E30R -2.25928 0.0118293 -0.000196327 7.52955e-06 -1.03664e-07 6.93325e-10 -2.49065e-12 4.64027e-15 -3.53060e-18
E40R -0.484317 0.00313481 0.000261087 -9.58241e-06 1.26258e-07 -8.34625e-10 2.99118e-12 -5.57403e-15 4.24534e-18
"""

# ---- Tables C.3 and C.4: lambda_cut and C for the 5x5 cases (layout as TABLE_A)
TABLE_C = """
X35 700
0.369289 4.23448e-05 -2.97006e-09 -4.57994e-13 4.31452e-17
0.00162165 -4.04859e-06 1.90709e-09 -2.99994e-13 1.52380e-17
-0.000285441 6.19443e-07 -2.94318e-10 4.70445e-14 -2.40857e-18
1.59422e-05 -3.19213e-08 1.49219e-11 -2.37573e-15 1.21414e-19
-2.83148e-07 5.27905e-10 -2.39178e-13 3.77860e-17 -1.92725e-21
X40 1900
0.355562 4.98757e-06 4.55709e-09 -4.41670e-13 1.09071e-17
0.000312686 5.05894e-07 -2.27231e-10 3.10411e-14 -1.33888e-18
-6.91695e-05 -7.16158e-08 3.29694e-11 -4.20651e-15 1.70653e-19
2.67311e-06 6.04336e-09 -2.61881e-12 3.22174e-16 -1.23395e-20
-3.60552e-08 -1.26708e-10 5.50867e-14 -6.76692e-18 2.56606e-22
X50A 600
0.370630 -1.61102e-05 1.74702e-08 -3.16679e-12 1.68045e-16
-0.00153840 7.15684e-06 -3.98608e-09 7.07782e-13 -3.97369e-17
8.44297e-05 -8.54571e-07 5.02182e-10 -9.00154e-14 5.06358e-18
-9.38403e-07 3.92471e-08 -2.35561e-11 4.25758e-15 -2.40424e-19
-1.80534e-08 -6.07714e-10 3.66824e-13 -6.65944e-17 3.77334e-21
X50B 850
0.364925 2.38971e-06 3.49962e-09 -4.42292e-13 1.42006e-17
-0.00172021 -1.83862e-07 4.99537e-10 -1.07578e-13 6.31790e-18
0.000229433 -2.22702e-10 -4.71730e-11 1.07137e-14 -6.35744e-19
-1.13573e-05 6.46914e-10 1.97760e-12 -4.55778e-16 2.67421e-20
1.79178e-07 -5.08483e-12 -3.31158e-14 7.22734e-18 -4.08760e-22
E20 950
0.303521 1.58975e-05 1.07446e-08 -2.11759e-12 1.03193e-16
-0.00348286 3.87721e-06 -1.34805e-09 1.85428e-13 -8.54107e-18
0.000493440 -5.19204e-07 1.62986e-10 -2.16487e-14 9.96719e-19
-2.52135e-05 2.59807e-08 -7.91240e-12 1.04137e-15 -4.78603e-20
4.10722e-07 -4.29314e-10 1.31039e-13 -1.71048e-17 7.80037e-22
E30 1000
0.289103 4.06453e-05 1.82651e-09 -9.75425e-13 5.49498e-17
0.0230209 -1.10844e-05 1.46127e-09 -2.54755e-14 -3.17078e-18
-0.00380266 2.06731e-06 -3.48739e-10 1.99446e-14 -1.99619e-19
0.000209123 -1.22496e-07 2.30080e-11 -1.62835e-15 3.46314e-20
-3.64811e-06 2.23781e-09 -4.45059e-13 3.45245e-17 -8.78266e-22
E40 650
0.345753 2.51081e-05 7.58865e-09 -1.85812e-12 9.88297e-17
-0.00331237 4.09577e-06 -1.41252e-09 1.83864e-13 -8.02126e-18
0.000441963 -5.86659e-07 2.06129e-10 -2.68441e-14 1.17311e-18
-2.10372e-05 2.81631e-08 -1.01798e-11 1.37669e-15 -6.20162e-20
3.24317e-07 -4.50714e-10 1.66822e-13 -2.29372e-17 1.04671e-21
E10R 750
0.283509 6.21468e-07 1.82945e-08 -3.22552e-12 1.57445e-16
-0.00160464 2.06506e-06 -8.75247e-10 1.19234e-13 -5.41886e-18
0.000160037 -3.99429e-09 -2.78930e-11 7.66229e-15 -4.79439e-19
-7.69713e-06 -6.43001e-09 4.86659e-12 -9.02578e-16 4.93893e-20
1.24242e-07 1.56065e-10 -1.06439e-13 1.86961e-17 -9.99181e-22
E30R 1000
0.313227 1.66762e-05 1.04173e-08 -2.05911e-12 1.00058e-16
-0.00487897 3.96007e-06 -1.27857e-09 1.56551e-13 -6.47686e-18
0.000643109 -4.73774e-07 1.37489e-10 -1.55152e-14 6.14124e-19
-3.16418e-05 2.11753e-08 -5.50482e-12 5.87376e-16 -2.24657e-20
5.06526e-07 -3.20817e-10 7.55759e-14 -7.47099e-18 2.68804e-22
E40R 900
0.328945 2.61617e-05 4.84095e-09 -1.22844e-12 6.14259e-17
0.00123525 -5.85481e-07 2.26149e-11 5.49969e-15 -3.48379e-19
-0.000189193 9.84340e-08 -6.98533e-12 -1.81117e-16 3.10827e-20
8.28390e-06 -4.06859e-09 -6.09666e-14 9.10942e-17 -5.94872e-21
-1.22710e-07 4.91876e-11 9.11209e-15 -2.90851e-18 1.68421e-22
"""

# ---- Table C.3, samples E10 and E20R: n in three steps.
# (lambda_cut1, 3x3 matrix for (C.3)), (lambda_cut2, 4x4 matrix for (C.6)/(C.7)
# with the offset log10(lambda_cut1) as printed in the equations).
# E10, second matrix, row 2: the paper prints "4.65902e-06 -  9.87335e-10";
# the stray minus sign is attached to the third number (see E10_SIGN below).
E10_SIGN = -1.0
C_STEPS = {
    "E10": (175.0, [[0.291927, 4.54945e-05, -1.96681e-10],
                    [0.000144810, -1.01807e-06, 8.48279e-11],
                    [-1.47214e-05, 2.13280e-08, -1.19527e-12]],
            1200.0, 2.2431035,
            [[0.454723, 1.43063e-06, -5.12403e-10, 2.65641e-14],
             [-0.00189216, 4.65902e-06, E10_SIGN * 9.87335e-10, 6.27582e-14],
             [4.61189e-05, -1.40322e-07, 3.43893e-11, -2.35977e-15],
             [-5.99311e-07, 1.84060e-09, -4.37328e-13, 3.04827e-17]]),
    "E20R": (250.0, [[0.286205, 3.86873e-05, -3.45899e-10],
                     [0.000185806, -1.49199e-07, 1.48446e-11],
                     [-8.79273e-06, -5.70200e-09, 1.55098e-12]],
             950.0, 2.3979594,
             [[0.465402, 4.73369e-06, -1.60286e-09, 2.96056e-13],
              [-0.000102724, -8.85351e-07, 3.33436e-10, -3.95540e-14],
              [-3.70759e-06, 1.44039e-07, -4.91816e-11, 5.53056e-15],
              [2.90672e-07, -3.23663e-09, 1.17669e-12, -1.31112e-16]]),
}

# ---- Table C.4: E_0..E_8 for X50B, slope of log n versus log lambda beyond lambda_cut
E_X50B = [-0.00342689, 4.86813e-05, -5.13022e-06, 1.79511e-07, -2.36441e-09,
          1.55339e-11, -5.51124e-14, 1.01526e-16, -7.64389e-20]

PREFIX = {"X35": "sil", "X40": "sil", "X50A": "pyr-mg100", "X50B": "pyr-mg100",
          "E10": "pyr-mg90", "E20": "pyr-mg80", "E30": "pyr-mg70", "E40": "pyr-mg60"}
MEASURED = (10.0, 100.0, 200.0, 300.0)   # temperatures with measured files in --lnk
SAMPLES = ["X35", "X40", "X50A", "X50B", "E10", "E20", "E30", "E40",
           "E10R", "E20R", "E30R", "E40R"]


def parse_matrix_table(text):
    out, name = {}, None
    for line in text.strip().splitlines():
        p = line.split()
        if len(p) == 2:
            name = p[0]; out[name] = (float(p[1]), [])
        else:
            assert len(p) == 5, line
            out[name][1].append([float(x) for x in p])
    assert all(len(m) == 5 for _, m in out.values())
    return out

A = parse_matrix_table(TABLE_A)
C = parse_matrix_table(TABLE_C)
B = {l.split()[0]: [float(x) for x in l.split()[1:]] for l in TABLE_B.strip().splitlines()}
assert set(A) == set(B) == set(SAMPLES) and set(C) | set(C_STEPS) == set(SAMPLES)
assert all(len(b) == 9 for b in B.values())


def poly2d(M, lam, T, x0=X0):
    """sum_ij M[j][i] * x^i * y^j, x = (log10 lam - x0)/STEP, y = (T-10)/10."""
    x = (math.log10(lam) - x0) / STEP
    y = (T - 10.0) / 10.0
    return sum(M[j][i] * x**i * y**j for j in range(len(M)) for i in range(len(M[j])))


def poly1d(c, T):
    return sum(cj * T**j for j, cj in enumerate(c))


def logk(s, lam, T):
    lcut, M = A[s]
    if lam <= lcut:
        return poly2d(M, lam, T)                                    # (C.1)
    return poly2d(M, lcut, T) + poly1d(B[s], T) * math.log10(lam / lcut)   # (C.2), normalised at lcut


def logn(s, lam, T):
    if s in C_STEPS:
        l1, M1, l2, x02, M2 = C_STEPS[s]
        if lam <= l1:
            return poly2d(M1, lam, T)                               # (C.3)
        return poly2d(M2, min(lam, l2), T, x02)                     # (C.6)/(C.7), then (C.4)
    lcut, M = C[s]
    if lam <= lcut:
        return poly2d(M, lam, T)                                    # (C.3)
    v = poly2d(M, lcut, T)                                          # (C.4)
    if s == "X50B":
        v += poly1d(E_X50B, T) * math.log10(lam / lcut)             # (C.5), normalised at lcut
    return v


def nk(s, lam, T):
    return 10 ** logn(s, lam, T), 10 ** logk(s, lam, T)


def key(s):
    return f"{PREFIX[s.rstrip('R')]}-{s.lower()}"


def read_lnk(path):
    head, rows = [], []
    for l in open(path):
        if l.startswith("#"):
            head.append(l)
        else:
            rows.append(l.split())
    rho = rows[0][1]
    return head, rho, [(float(a), b, c) for a, b, c in rows[1:]]


def validate(lnkdir):
    print("ratio interpolation/file, 80 micron - 10 cm:  median [min, max]")
    for s in SAMPLES:
        for T in (10, 100, 200, 300):
            _, _, rows = read_lnk(os.path.join(lnkdir, f"{key(s)}-T{T:03d}K-Demyk2022.lnk"))
            rn, rk = [], []
            for lam, n, k in rows:
                if LMIN <= lam <= LMAX:
                    ni, ki = nk(s, lam, T)
                    rn.append(ni / float(n)); rk.append(ki / float(k))
            med = lambda r: sorted(r)[len(r) // 2]
            print(f"{s:5s} {T:3d} K  n: {med(rn):.3f} [{min(rn):.3f}, {max(rn):.3f}]"
                  f"   k: {med(rk):.3f} [{min(rk):.3f}, {max(rk):.3f}]")


def write(lnkdir, outdir, temps, copy_measured=False):
    os.makedirs(outdir, exist_ok=True)
    nfiles = ncopied = 0
    for s in SAMPLES:
        head, rho, rows = read_lnk(os.path.join(lnkdir, f"{key(s)}-T010K-Demyk2022.lnk"))
        keep = {m.group(1): l for l in head for m in [re.match(r"# (Class:|State:|Formula:)", l)] if m}
        i = head.index("# References and DOIs\n")
        refs = "".join(head[i:head.index("#\n", i)])      # references, DOIs, SSHADE policy
        grid = [r for r in rows if r[0] <= LMAX]
        for T in temps:
            if not 10.0 <= T <= 300.0:
                sys.exit(f"temperature {T} outside 10-300 K")
            tname = f"{T:03.0f}" if float(T).is_integer() else f"{T:05.1f}"
            out = os.path.join(outdir, f"{key(s)}-T{tname}K-Demyk2022.lnk")
            if T in MEASURED and copy_measured:
                with open(os.path.join(lnkdir, os.path.basename(out))) as fi, open(out, "w") as fo:
                    fo.write(fi.read())
                nfiles += 1; ncopied += 1
                continue
            with open(out, "w") as f:
                f.write(f"# Amorphous silicate {s} at T = {T:g} K, INTERPOLATED in temperature\n")
                f.write("# Demyk, K. et al 2022, A&A 666, A192\n#\n")
                f.write("# n and k at 80 micron - 10 mm are computed from the polynomial\n")
                f.write("# interpolation formulae of Appendix C of the paper (Eqs. C.1-C.7,\n")
                f.write("# Tables C.1-C.4) with demyk_interpolate.py.  Below 80 micron there is\n")
                f.write("# no temperature dependence and the values are those of the 10 K data.\n")
                f.write("# The formulae are polynomial fits, not a physical model; the paper\n")
                f.write("# quotes errors of a few percent on n and 5-20% on k, and they do not\n")
                f.write("# reproduce the measured-temperature files exactly.  n and k can be\n")
                f.write("# discontinuous at 80 micron.  From 10 mm to 10 cm the long-wavelength\n")
                f.write("# expressions (power law for k, Eq. C.2; Eqs. C.4/C.5 for n) are\n")
                f.write("# continued, as in the authors' extrapolation of the measured files.\n")
                if T in MEASURED:
                    f.write("# NOTE: measured data exist at this temperature.  This file is the\n")
                    f.write("# interpolation formula evaluated at that temperature, not the data.\n")
                f.write("#\n" + refs + "#\n")
                f.write(f"# Name:        Amorphous silicate {s} {T:g} K (interpolated)\n")
                f.write(keep["Class:"] + keep["State:"] + keep["Formula:"])
                f.write(f"# Temperature: {T:g}\n")
                f.write("".join(l for l in head if l.startswith("# ADS-link:")))
                f.write("".join(l for l in head if l.startswith("# BibTeX-key:")) + "#\n")
                f.write("# lam[micron]   n   k\n")
                f.write(f"{len(grid)}  {rho}\n")
                for lam, n, k in grid:
                    if lam >= LMIN:
                        ni, ki = nk(s, lam, T)
                        n, k = f"{ni:.5f}", f"{ki:.5e}"
                    f.write(f"{lam:14.7e} {n:>9s} {k:>12s}\n")
            nfiles += 1
    print(f"wrote {nfiles} files to {outdir} ({ncopied} of them copies of measured data)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lnk", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("-o", "--outdir")
    ap.add_argument("--copy-measured", action="store_true",
                    help="at 10, 100, 200, 300 K copy the measured files instead of interpolating")
    ap.add_argument("--temps", type=float, nargs="+", default=[float(t) for t in range(10, 301, 5)])
    a = ap.parse_args()
    if a.validate:
        validate(a.lnk)
    if a.outdir:
        write(a.lnk, a.outdir, a.temps, a.copy_measured)
    if not (a.validate or a.outdir):
        ap.print_help()
