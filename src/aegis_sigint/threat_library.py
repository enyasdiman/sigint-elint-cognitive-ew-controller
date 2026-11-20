"""Radar Emitter Threat Library and Closed-Loop Cognitive EW Controller."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from aegis_core.types import ECMCommand
from .deinterleaver import EmitterTrack


@dataclass
class ThreatSignature:
    """Known radar emitter profile stored in an ESM/ELINT Threat Library."""

    threat_id: str
    name: str
    role: str                     # FIRE_CONTROL, INTERCEPTOR, SURVEILLANCE, NAV
    priority: int                 # 1 = Highest lethality, 5 = Lowest
    rf_min_hz: float
    rf_max_hz: float
    pri_min_s: float
    pri_max_s: float
    pw_min_s: float
    pw_max_s: float
    expected_modulations: Sequence[str] = field(default_factory=lambda: ("LFM_UP",))
    recommended_ecm: ECMCommand = field(default_factory=lambda: ECMCommand(mode="RGPO_VGPO", jsr_db=10.0))


@dataclass
class ThreatMatch:
    """Result of matching a deinterleaved EmitterTrack against the ThreatLibrary."""

    track: EmitterTrack
    signature: Optional[ThreatSignature]
    confidence: float             # [0.0, 1.0]
    ecm_command: ECMCommand


class ThreatLibrary:
    """Database of known RF radar emitters and associated DRFM countermeasure playbooks."""

    def __init__(self, signatures: Optional[List[ThreatSignature]] = None) -> None:
        self.signatures: List[ThreatSignature] = (
            list(signatures) if signatures is not None else self.default_xband_library()
        )

    @staticmethod
    def default_xband_library() -> List[ThreatSignature]:
        return [
            ThreatSignature(
                threat_id="THR-FC-01",
                name="AEGIS-XBand-FireControl",
                role="FIRE_CONTROL",
                priority=1,
                rf_min_hz=9.99e9,
                rf_max_hz=10.01e9,
                pri_min_s=170e-6,
                pri_max_s=230e-6,
                pw_min_s=7e-6,
                pw_max_s=13e-6,
                expected_modulations=("LFM_UP", "LFM_DOWN"),
                recommended_ecm=ECMCommand(
                    mode="RGPO_VGPO",
                    jsr_db=10.0,
                    params={"range_offset_m": 600.0, "vel_offset_mps": 25.0},
                ),
            ),
            ThreatSignature(
                threat_id="THR-INT-02",
                name="Barker-Airborne-Interceptor",
                role="INTERCEPTOR",
                priority=2,
                rf_min_hz=10.005e9,
                rf_max_hz=10.025e9,
                pri_min_s=100e-6,
                pri_max_s=155e-6,
                pw_min_s=4e-6,
                pw_max_s=9e-6,
                expected_modulations=("BPSK_BARKER",),
                recommended_ecm=ECMCommand(
                    mode="ISRJ",
                    jsr_db=9.0,
                    params={"slice_period_us": 1.5, "duty_cycle": 0.5, "repeat_count": 2},
                ),
            ),
            ThreatSignature(
                threat_id="THR-SURV-03",
                name="CW-Maritime-Surveillance",
                role="SURVEILLANCE",
                priority=3,
                rf_min_hz=9.975e9,
                rf_max_hz=9.995e9,
                pri_min_s=280e-6,
                pri_max_s=420e-6,
                pw_min_s=2e-6,
                pw_max_s=6e-6,
                expected_modulations=("CW",),
                recommended_ecm=ECMCommand(
                    mode="FALSE_TARGETS",
                    jsr_db=8.0,
                    params={"count": 3},
                ),
            ),
        ]

    def match_track(self, track: EmitterTrack) -> ThreatMatch:
        """Score a deinterleaved EmitterTrack against all library signatures."""
        best_sig: Optional[ThreatSignature] = None
        best_score = 0.0

        for sig in self.signatures:
            score = 0.0
            # 1) RF match (weight 0.30)
            if sig.rf_min_hz <= track.rf_hz <= sig.rf_max_hz:
                score += 0.30
            # 2) PRI match (weight 0.30)
            if sig.pri_min_s <= track.pri_s <= sig.pri_max_s:
                score += 0.30
            # 3) PW match (weight 0.20)
            if sig.pw_min_s <= track.pw_s <= sig.pw_max_s:
                score += 0.20
            # 4) Intra-pulse MOP match (weight 0.20)
            if track.modulation in sig.expected_modulations:
                score += 0.20

            if score > best_score:
                best_score = score
                best_sig = sig

        if best_sig is not None and best_score >= 0.65:
            return ThreatMatch(
                track=track,
                signature=best_sig,
                confidence=best_score,
                ecm_command=best_sig.recommended_ecm,
            )

        # Unknown threat fallback: conservative barrage/false-target response
        return ThreatMatch(
            track=track,
            signature=None,
            confidence=best_score,
            ecm_command=ECMCommand(mode="FALSE_TARGETS", jsr_db=8.0, params={"count": 2}),
        )


class CognitiveEWController:
    """Closed-loop Cognitive EW manager: evaluates all emitters and tasks the DRFM."""

    def __init__(self, library: Optional[ThreatLibrary] = None) -> None:
        self.library = library if library is not None else ThreatLibrary()

    def assess_environment(self, tracks: Sequence[EmitterTrack]) -> List[ThreatMatch]:
        """Classify all deinterleaved emitters and sort by threat priority (highest first)."""
        matches = [self.library.match_track(t) for t in tracks]
        matches.sort(
            key=lambda m: (
                m.signature.priority if m.signature is not None else 99,
                -m.confidence,
                -m.track.pa_db,
            )
        )
        return matches

    def select_primary_response(self, tracks: Sequence[EmitterTrack]) -> Optional[ThreatMatch]:
        """Return the highest-priority ThreatMatch and its ECMCommand to task the DRFM."""
        ranked = self.assess_environment(tracks)
        return ranked[0] if ranked else None
