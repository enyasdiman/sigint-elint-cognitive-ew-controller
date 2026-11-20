"""AEGIS-DRFM Extension 1: SIGINT / ELINT Pulse Detection, Deinterleaving, and Cognitive ESM."""

from .pulse_detector import classify_intra_pulse_mop, detect_pulses_iq
from .deinterleaver import EmitterTrack, deinterleave_sdif
from .threat_library import CognitiveEWController, ThreatLibrary, ThreatMatch, ThreatSignature

__all__ = [
    "detect_pulses_iq",
    "classify_intra_pulse_mop",
    "EmitterTrack",
    "deinterleave_sdif",
    "ThreatSignature",
    "ThreatLibrary",
    "ThreatMatch",
    "CognitiveEWController",
]
