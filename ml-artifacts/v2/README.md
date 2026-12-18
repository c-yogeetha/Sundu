# Sundu fish detector — v2 candidate

This directory contains the trained single-class fish detector candidate and its evaluation evidence.

## Files

- best.onnx: selected YOLO11n ONNX model (640×640, one class: fish).
- best.pt: selected YOLO11n PyTorch checkpoint.
- sundu_model_v2.zip: original 14.77 MB Kaggle output bundle.
- runtime/onnx_detector.py: CPU inference adapter (NumPy, OpenCV, ONNX Runtime only).
- runtime/requirements.txt: minimal inference dependencies.
- runtime/smoke_test.py: model-load and output-shape smoke test.
- model_card.md, model_comparison.csv, confidence_sweep.csv: evaluation and operating-point details.
- dataset_manifest.csv, dataset_report.json: dataset provenance/composition and preparation summary.
- model_contract.json: model input/output contract.
- results.csv, args.yaml: YOLO11n training metrics and training configuration.
- SHA256SUMS.txt: checksums from the original training bundle.

## Reproduce the local CPU smoke test

From this directory:

    python -m venv .venv
    . .venv/bin/activate
    pip install -r runtime/requirements.txt
    python runtime/smoke_test.py

## Model choice and results

Both YOLO26n and YOLO11n were trained for 100 epochs. YOLO11n was selected because it scored slightly higher on the separate, hand-labelled aquarium exam split. YOLO26n was slightly better on the ordinary held-out test split. See model_comparison.csv and model_card.md.

The selected YOLO11n scores were:
- Test split (343 images): mAP50 0.8795, mAP50–95 0.5152, precision 0.9008, recall 0.8238.
- Aquarium exam split (454 images): mAP50 0.2285, mAP50–95 0.1103, precision 0.3591, recall 0.3147.
- At the chosen 0.30 confidence threshold, the threshold sweep recorded precision 0.3296, recall 0.2465 and a 0.7467 false-alarm rate on negative exam images (304 negative images).

IMPORTANT: This is a technically loadable and decoder-verified research candidate, not a production-approved detector. The aquarium exam performance and false-alarm rate are weak. Do not represent it as a reliable general-purpose aquarium detector until the domain-shift failure modes are addressed and it is re-evaluated.

The backend worker is not integrated with this model yet and remains in MOCK_NO_MODEL mode. This artifact does not implement fish tracking, behaviour-event extraction or stress scoring.
