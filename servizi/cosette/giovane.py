"""Il ritocco della voce, con il solo numpy: nota e timbro si spostano separatamente (TD-PSOLA)."""
import numpy as np


def note(x, hz, passo=.005, lo=90, hi=420):
    """L'altezza della voce ogni 5 ms; 0 dove non c'e' (silenzi, esse, effe)."""
    n, p = int(hz * .04), int(hz * passo)
    z, F = np.pad(x, n), []
    for a in range(0, len(x), p):
        y = z[a + n // 2:a + n // 2 + n]
        y = y - y.mean()
        e = (y * y).sum()
        if e / n < 2e-5:
            F.append(0)
            continue
        c = np.fft.irfft(abs(np.fft.rfft(y, 4 * n)) ** 2)[:n] / (e * (1 - np.arange(n) / n * .999))
        r = c[int(hz / hi):int(hz / lo)]
        m = r.max()
        if m < .55:
            F.append(0)
            continue
        k = np.flatnonzero((r > .88 * m) & (r >= np.roll(r, 1)) & (r >= np.roll(r, -1)))
        F.append(hz / (int(hz / hi) + (k[0] if len(k) else r.argmax())))
    F = np.array(F, float)
    if not (F > 0).any():
        return F, p
    med = np.median(F[F > 0])
    F[(F > med * 1.9) | (F < med * .52)] = 0
    return np.array([np.median(F[max(0, i - 3):i + 4]) for i in range(len(F))]), p


def giovane(x, hz, nota, timbro):
    """La stessa frase, lunga uguale, con quella nota media e la gola piu' corta di `timbro` volte."""
    F, p = note(x, hz)
    if not (F > 0).any():
        return x
    media = np.exp(np.log(F[F > 0]).mean())

    def f(t):
        return F[min(int(t / p), len(F) - 1)]
    segni, t = [], 0.                                         # un segno per ogni colpo delle corde vocali
    while t < len(x):
        q = f(t)
        T = hz / q if q else hz * .005
        if q and segni and segni[-1][2]:
            c, L, g, o = int(t), int(T * .5), int(T * .2), segni[-1][0]
            if o - L > 0 and c - L - g > 0 and c + L + g < len(x):
                rif = x[o - L:o + L]
                t = c + max(range(-g, g + 1), key=lambda d: rif @ x[c + d - L:c + d + L]
                            / (np.linalg.norm(x[c + d - L:c + d + L]) + 1e-6))
        elif q:
            w = x[int(t):int(t) + int(T)]
            t = int(t) + (abs(w).argmax() if len(w) else 0)
        segni.append((int(t), T, bool(q)))
        t += T
    dove, qui = np.array([s[0] for s in segni]), np.arange(len(x))
    y, peso, u = np.zeros(len(x) + hz), np.zeros(len(x) + hz), 0.
    while u < len(x):
        c, T, suona = segni[abs(dove - u).argmin()]
        k = timbro if suona else 1.
        N = int(T / k)
        j = np.arange(-N, N + 1)
        g = .5 + .5 * np.cos(np.pi * j / (N + 1))
        s, b = np.interp(c + j * k, qui, x, 0, 0) * g, int(u) - N
        i = max(0, -b)
        y[b + i:b + len(s)] += s[i:]
        peso[b + i:b + len(s)] += g[i:]
        q = f(u)
        u += hz / np.clip(nota * q / media, nota * .65, nota * 1.7) if q and suona else hz * .005
    return y[:len(x)] / np.maximum(peso[:len(x)], .6)


def senza_rincorsa(x, hz):
    """Toglie la prima parola ("Allora."): None se la pausa che la segue non e' dove deve stare."""
    p = int(hz * .01)
    e = np.array([np.sqrt((x[i:i + p] ** 2).mean()) for i in range(0, len(x) - p, p)])
    if not len(e):
        return None
    s = e > max(e.max() * .04, .003)
    a = int(s.argmax())
    i = a + 25
    while i < min(a + 82, len(s)):                            # la parola dura da 0,4 a 0,7 secondi
        if s[i]:
            i += 1
            continue
        j = i
        while j < len(s) and not s[j]:
            j += 1
        if j - i >= 12:
            return x[max(j - 5, i) * p:] if j < len(s) else None
        i = j
    return None
