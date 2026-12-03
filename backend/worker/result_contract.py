from datetime import datetime, timezone
from typing import Any


def mock_result(duration_seconds: float | None, view_type: str) -> dict[str, Any]:
    """An explicit placeholder result; it must never imply model inference ran."""
    return {
        "mode": "MOCK_NO_MODEL",
        "durationSec": duration_seconds,
        "fps": None,
        "viewType": view_type,
        "fish": [],
        "warnings": [
            "Mock inference worker only: no fish detection or stress analysis was performed.",
            "The ONNX model has not been connected yet. No detections or stress scores are being fabricated.",
        ],
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
