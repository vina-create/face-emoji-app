from __future__ import annotations

import csv
import io
from typing import Any


def export_readings_to_csv(readings: list[dict[str, Any]]) -> str:
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=["timestamp", "emotion", "confidence", "face_count"],
    )
    writer.writeheader()
    for reading in readings:
        writer.writerow(
            {
                "timestamp": reading.get("timestamp"),
                "emotion": reading.get("emotion"),
                "confidence": reading.get("confidence"),
                "face_count": reading.get("face_count"),
            }
        )
    return output.getvalue()
