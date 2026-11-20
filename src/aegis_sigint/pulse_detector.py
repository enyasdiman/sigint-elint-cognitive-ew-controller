"""Blind wideband IQ pulse detection, PDW extraction, and intra-pulse MOP classification."""

from __future__ import annotations

from typing import List, Tuple

import numpy as np

from aegis_core.types import PDW


def classify_intra_pulse_mop(
    pulse_iq: np.ndarray,
    fs_hz: float,
) -> Tuple[str, float, float]:
    """Classify Modulation-on-Pulse (MOP) and estimate baseband center frequency & chirp BW.

    Returns:
        (modulation_label, f_center_hz, est_bw_hz)
        Labels: 'LFM_UP', 'LFM_DOWN', 'BPSK_BARKER', 'CW'
    """
    n = len(pulse_iq)
    if n < 8:
        return "CW", 0.0, 0.0

    # Trim 5% edges to avoid rise/fall noise transients
    trim = max(1, int(0.05 * n))
    seg = pulse_iq[trim : n - trim] if n > 20 else pulse_iq
    m = len(seg)

    # 1) Baseband center frequency from FFT peak (quadratic interpolation)
    n_fft = 1 << int(np.ceil(np.log2(max(m * 4, 256))))
    spec = np.abs(np.fft.fft(seg, n=n_fft))
    freqs = np.fft.fftfreq(n_fft, d=1.0 / fs_hz)
    # Power-weighted centroid around main energy band (> -10 dB from peak)
    pow_spec = spec ** 2
    mask = pow_spec >= 0.1 * float(np.max(pow_spec))
    f_center = float(np.sum(freqs[mask] * pow_spec[mask]) / max(float(np.sum(pow_spec[mask])), 1e-18))

    # Mix down to near-zero baseband for clean phase/inst-freq analysis
    t_seg = np.arange(m, dtype=np.float64) / fs_hz
    base = seg * np.exp(-1j * 2.0 * np.pi * f_center * t_seg)

    # 2) Instantaneous frequency via conjugate product: angle(x[n] * conj(x[n-1]))
    dphi = np.angle(base[1:] * np.conj(base[:-1]))
    inst_freq = dphi * (fs_hz / (2.0 * np.pi))

    # Check for BPSK phase reversals (~ +/- pi jumps in dphi)
    # In BPSK, most samples have |dphi| < 0.4 rad, while chip transitions have |dphi| > 2.2 rad
    pi_jumps = int(np.sum(np.abs(dphi) > 2.2))
    small_steps_ratio = float(np.mean(np.abs(dphi) < 0.6))

    # Smooth instantaneous frequency slightly to test linear chirp trend
    if len(inst_freq) >= 12:
        k = max(3, min(7, len(inst_freq) // 10))
        smooth_f = np.convolve(inst_freq, np.ones(k) / k, mode="valid")
        t_f = np.arange(len(smooth_f), dtype=np.float64) / fs_hz
        slope, intercept = np.polyfit(t_f, smooth_f, 1)
        pred = slope * t_f + intercept
        ss_res = float(np.sum((smooth_f - pred) ** 2))
        ss_tot = float(np.sum((smooth_f - np.mean(smooth_f)) ** 2)) + 1e-12
        r2 = 1.0 - ss_res / ss_tot
        est_bw = abs(slope) * (len(seg) / fs_hz)
    else:
        slope, r2, est_bw = 0.0, 0.0, 0.0

    # Decision tree
    if r2 > 0.70 and est_bw > 1.5e6:
        label = "LFM_UP" if slope > 0 else "LFM_DOWN"
        return label, f_center, float(est_bw)

    if pi_jumps >= 2 and small_steps_ratio > 0.65:
        return "BPSK_BARKER", f_center, float(est_bw)

    return "CW", f_center, float(est_bw)


def detect_pulses_iq(
    iq_stream: np.ndarray,
    fs_hz: float,
    rf_center_hz: float = 10.0e9,
    threshold_db_above_noise: float = 10.0,
    min_pw_s: float = 0.4e-6,
    merge_gap_s: float = 0.15e-6,
) -> List[PDW]:
    """Blindly detect radar pulses in a continuous complex IQ stream and extract PDWs.

    Uses robust Median-based noise power estimation so high-duty-cycle pulse trains
    do not bias the noise floor.
    """
    iq = np.asarray(iq_stream, dtype=np.complex128)
    power = np.abs(iq) ** 2

    # Smooth envelope lightly (5-sample moving average) to suppress single-sample noise spikes
    win_len = max(3, int(round(0.1e-6 * fs_hz)))
    if win_len % 2 == 0:
        win_len += 1
    env_pow = np.convolve(power, np.ones(win_len) / win_len, mode="same")

    # Robust noise floor: for exponential power distribution, median = ln(2) * mean
    noise_mean_est = float(np.median(env_pow)) / np.log(2.0)
    noise_mean_est = max(noise_mean_est, 1e-18)
    thresh_lin = noise_mean_est * (10.0 ** (threshold_db_above_noise / 10.0))

    above = env_pow > thresh_lin
    if not np.any(above):
        return []

    # Find rising and falling edges
    padded = np.concatenate(([False], above, [False]))
    diff = np.diff(padded.astype(np.int8))
    starts = np.where(diff == 1)[0]
    ends = np.where(diff == -1)[0]

    # Merge tiny dropouts inside a pulse (e.g., BPSK phase transitions or fading)
    max_gap_samp = max(1, int(round(merge_gap_s * fs_hz)))
    merged_starts = [int(starts[0])]
    merged_ends = [int(ends[0])]
    for s, e in zip(starts[1:], ends[1:]):
        if int(s) - merged_ends[-1] <= max_gap_samp:
            merged_ends[-1] = int(e)
        else:
            merged_starts.append(int(s))
            merged_ends.append(int(e))

    min_samp = max(4, int(round(min_pw_s * fs_hz)))
    pdws: List[PDW] = []

    for s, e in zip(merged_starts, merged_ends):
        if (e - s) < min_samp:
            continue
        seg = iq[s:e]
        toa_s = s / fs_hz
        pw_s = (e - s) / fs_hz
        pa_db = float(10.0 * np.log10(max(float(np.mean(np.abs(seg) ** 2)), 1e-18)))
        mop, f_base, _ = classify_intra_pulse_mop(seg, fs_hz)
        pdws.append(
            PDW(
                toa_s=toa_s,
                pw_s=pw_s,
                rf_hz=rf_center_hz + f_base,
                pa_db=pa_db,
                pri_s=None,
                modulation=mop,
                emitter_id=None,
            )
        )

    return pdws
