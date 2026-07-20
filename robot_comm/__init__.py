"""Reusable robot serial communication helpers.

This package is intentionally independent from PyQt so it can be reused by
the PC debugger, the calibration workstation, and the RDK X5 runtime.
"""

from robot_comm.protocol import ProtocolPacker, StatusFrame
from robot_comm.stream_parser import FrameStreamParser

__all__ = [
    "FrameStreamParser",
    "ProtocolPacker",
    "StatusFrame",
]
