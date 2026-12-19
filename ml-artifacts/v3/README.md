# Sundu V3 release artifacts

This folder contains the validated single-class fish detector candidate, its dataset provenance, runtime decoder and evaluation evidence.

## Recommended model

- Weights: `release/best.pt`
- ONNX: `release/best.onnx`
- Recommended confidence: **0.50**
- Input: `[1, 3, 640, 640]`, float32, RGB scaled 0–1, centred letterbox with padding 114
- Output: `output0 [1, 5, 8400]`
- Decoder: `release/runtime/onnx_detector.py`

## Test evidence

The group-held-out test split contains 453 images (392 fish-positive and 61 negative-only). V3 box metrics: precision 0.8802, recall 0.7705, mAP50 0.8481, mAP50–95 0.4974.

The recommended 0.50 threshold was selected on validation with a maximum 5% negative-only image false-alarm target. On validation, it flagged 1/45 negative-only images and detected 370/399 positive images. On the held-out test, it flagged 4/61 negative-only images and detected 376/392 positive images.

V2 evaluated on the same test split, with its own validation-selected confidence 0.75, also flagged 4/61 negative-only images but detected 300/392 positive images. V3 therefore has substantially higher positive-image detection at the same observed false-alarm count. A higher-recall V3 alternative at confidence 0.30 is retained in `release/metrics_v3_conf030.json`; its test operating point detected 381/392 positives and flagged 7/61 negatives.

## Provenance and limitations

V3 uses the existing Sundu V2 dataset plus 184 unique images from `Libre-YOLO/aquarium-qlnqy`, a 638-image YOLO-format mirror of the Aquarium QLNY / Roboflow 100 dataset, licensed CC BY 4.0. All 454 existing exam image names were exact duplicates in the mirror; those duplicate copies were excluded. The original exam images were re-split by normalized video group after recording the V2 baseline. Non-target animal boxes were dropped while retaining images as background negatives.

The complete dataset manifest and report are in `release/dataset_manifest.csv` and `release/dataset_report.json`. Keep CC BY 4.0 attribution, including the Roboflow 100 dataset/paper reference in the model card.

The ONNX runtime smoke test is documented in `release/onnx_validation.json`. This package validates object detection only. It does not yet prove ByteTrack, behaviour metrics, stress interpretation, suggestion rules, or the complete backend worker path. The exact requested Claude source `goldfish-aivvq` remains unverified and is not represented as included.
