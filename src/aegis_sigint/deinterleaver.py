"""Multi-emitter radar pulse train deinterleaving via SDIF (Sequential Difference Histogram)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import List, Tuple

import numpy as np

from aegis_core.types import PDW


@dataclass
class EmitterTrack:
    """Deinterleaved radar emitter summary extracted from a PDW stream."""

    emitter_id: str
    rf_hz: float
    pri_s: float
    pw_s: float
    pa_db: float
    modulation: str
    pulse_count: int
    pdws: List[PDW] = field(default_factory=list)


def _extract_chain_for_pri(
    pdws: List[PDW],
    indices: List[int],
    pri_est: float,
    pri_tol: float,
    max_missing: int = 2,
) -> List[int]:
    """Extract the longest coherent pulse train matching pri_est (tolerating missed pulses)."""
    toas = np.array([pdws[i].toa_s for i in indices], dtype=np.float64)
    n = len(indices)
    best_chain: List[int] = []

    for start_pos in range(n):
        chain = [start_pos]
        last_t = toas[start_pos]
        pos = start_pos + 1
        while pos < n:
            dt = toas[pos] - last_t
            if dt < pri_est - pri_tol:
                pos += 1
                continue
            # Check integer multiples 1..max_missing+1 for missed pulses
            matched = False
            for k in range(1, max_missing + 2):
                if abs(dt - k * pri_est) <= k * pri_tol:
                    chain.append(pos)
                    last_t = toas[pos]
                    matched = True
                    break
            if not matched and dt > (max_missing + 1) * pri_est + pri_tol:
                break
            pos += 1
        if len(chain) > len(best_chain):
            best_chain = chain
            # Early exit if we captured almost the whole cluster
            if len(best_chain) >= n - 1:
                break

    return [indices[p] for p in best_chain]


def _precluster_rf_pw(
    pdws: List[PDW],
    rf_tol_hz: float,
    pw_tol_s: float,
) -> List[List[int]]:
    """Coarse clustering on RF and PW before running SDIF PRI extraction."""
    clusters: List[List[int]] = []
    for idx, p in enumerate(pdws):
        placed = False
        for cl in clusters:
            rf_med = float(np.median([pdws[i].rf_hz for i in cl]))
            pw_med = float(np.median([pdws[i].pw_s for i in cl]))
            if abs(p.rf_hz - rf_med) <= rf_tol_hz and abs(p.pw_s - pw_med) <= pw_tol_s:
                cl.append(idx)
                placed = True
                break
        if not placed:
            clusters.append([idx])
    return clusters


def deinterleave_sdif(
    pdws: List[PDW],
    pri_min_s: float = 20e-6,
    pri_max_s: float = 2000e-6,
    bin_width_s: float = 2.0e-6,
    min_pulses_per_emitter: int = 4,
    rf_tol_hz: float = 2.5e6,
    pw_tol_s: float = 2.0e-6,
) -> Tuple[List[EmitterTrack], List[PDW]]:
    """Deinterleave an interleaved PDW list into distinct EmitterTracks using RF/PW + SDIF.

    Returns:
        (tracks, unassigned_pdws)
    """
    if not pdws:
        return [], []

    # Sort PDWs chronologically by TOA
    sorted_pdws = sorted(pdws, key=lambda p: p.toa_s)
    clusters = _precluster_rf_pw(sorted_pdws, rf_tol_hz=rf_tol_hz, pw_tol_s=pw_tol_s)

    tracks: List[EmitterTrack] = []
    unassigned_indices: List[int] = []
    emitter_counter = 1

    n_bins = max(10, int(np.ceil((pri_max_s - pri_min_s) / bin_width_s)))
    bin_edges = np.linspace(pri_min_s, pri_max_s, n_bins + 1)

    for cluster in clusters:
        remaining = list(cluster)

        while len(remaining) >= min_pulses_per_emitter:
            toas = np.array([sorted_pdws[i].toa_s for i in remaining], dtype=np.float64)
            found_emitter = False

            # SDIF levels: k = 1, 2, 3
            for level in range(1, min(4, len(remaining))):
                diffs = toas[level:] - toas[:-level]
                valid = diffs[(diffs >= pri_min_s) & (diffs <= pri_max_s)]
                if len(valid) < min_pulses_per_emitter - 1:
                    continue

                hist, _ = np.histogram(valid, bins=bin_edges)
                pk_bin = int(np.argmax(hist))
                pk_count = int(hist[pk_bin])

                # Adaptive SDIF threshold
                thresh = max(min_pulses_per_emitter - 1, int(0.35 * len(remaining) / level))
                if pk_count < thresh:
                    continue

                # Refine PRI estimate using exact diffs falling near the peak bin
                center = 0.5 * (bin_edges[pk_bin] + bin_edges[pk_bin + 1])
                in_bin = valid[np.abs(valid - center) <= 1.5 * bin_width_s]
                pri_est = float(np.median(in_bin)) if len(in_bin) > 0 else float(center)

                chain_idx = _extract_chain_for_pri(
                    sorted_pdws, remaining, pri_est=pri_est, pri_tol=max(2.0 * bin_width_s, 0.03 * pri_est)
                )
                if len(chain_idx) >= min_pulses_per_emitter:
                    em_id = f"EM-{emitter_counter:02d}"
                    emitter_counter += 1

                    chain_pdws = [sorted_pdws[i] for i in chain_idx]
                    # Compute refined PRI from consecutive diffs in extracted chain
                    c_toas = np.array([p.toa_s for p in chain_pdws], dtype=np.float64)
                    c_diffs = np.diff(c_toas)
                    # Filter out missed-pulse gaps (close to 1x pri_est)
                    single_diffs = c_diffs[np.abs(c_diffs - pri_est) <= 0.15 * pri_est]
                    pri_refined = float(np.median(single_diffs)) if len(single_diffs) > 0 else pri_est

                    for p in chain_pdws:
                        p.emitter_id = em_id
                        p.pri_s = pri_refined

                    mop_votes = Counter(p.modulation for p in chain_pdws)
                    dominant_mop = mop_votes.most_common(1)[0][0]

                    tracks.append(
                        EmitterTrack(
                            emitter_id=em_id,
                            rf_hz=float(np.median([p.rf_hz for p in chain_pdws])),
                            pri_s=pri_refined,
                            pw_s=float(np.median([p.pw_s for p in chain_pdws])),
                            pa_db=float(np.median([p.pa_db for p in chain_pdws])),
                            modulation=dominant_mop,
                            pulse_count=len(chain_pdws),
                            pdws=chain_pdws,
                        )
                    )

                    used_set = set(chain_idx)
                    remaining = [i for i in remaining if i not in used_set]
                    found_emitter = True
                    break

            if not found_emitter:
                break

        unassigned_indices.extend(remaining)

    unassigned = [sorted_pdws[i] for i in unassigned_indices]
    return tracks, unassigned
