# Sundu v3 fish detector

## Model
YOLO11n warm-start fine-tune from the Sundu v2 checkpoint. Training reached 38 epochs with early stopping; best checkpoint at epoch 29. Single target class: fish (class id 0). Input 640x640, RGB float32 in 0..1, centred letterbox with padding 114.

## Recommended operating point
Confidence 0.50. This value was selected using validation only with a maximum 5% negative-only image false-alarm target. On validation: 1/45 negative-only images flagged (2.22%); 370/399 positive images detected (92.73%). On the separate group-held-out test split: 4/61 negative-only images flagged (6.56%); 376/392 positive images detected (95.92%).

## Box-level held-out test
V3: precision 0.8802, recall 0.7705, mAP50 0.8481, mAP50-95 0.4974. V2 on the same split: precision 0.8390, recall 0.6848, mAP50 0.7422, mAP50-95 0.4285.

## Threshold trade-off
An alternate high-recall threshold 0.30 yielded 381/392 positive images detected (97.19%) and 7/61 negative-only images flagged (11.48%) on test. Prefer 0.50 as the release default for a more conservative false-alarm trade-off; 0.30 is available as a higher-recall option. Thresholds were selected using validation, never the test split. See operating_point_comparison.json and validation_threshold_sweep.csv.

## Dataset and licence
Existing Sundu v2 data plus 184 unique additional images from Libre-YOLO/aquarium-qlnqy (CC BY 4.0), a 638-image YOLO mirror of the Aquarium QLNY / Roboflow 100 dataset. The 454 exact filename overlaps with the previous aquarium exam were excluded from the HF copy. The existing 454 exam images were re-split by normalized video group after recording the v2 baseline. Other aquatic classes were kept as images but their boxes were removed; only target fish boxes remain. Image payloads were symlinked during preparation, not duplicated. Preserve CC BY 4.0 attribution to dataset authors / Roboflow 100 (Ciaglia et al., 2022).

## Runtime validation
ONNX export: output0 [1,5,8400], float32; CPU ONNX Runtime smoke inference returned finite values. Existing NumPy/OpenCV decoder loaded the export and matched PyTorch detection counts on 10 held-out sample images (87 boxes each overall). This is a sample smoke/parity check, not a full frame-by-frame equivalence guarantee.

## Limitations
This model detects and localises target aquarium fish. It does not track identities across video or diagnose stress by itself. ByteTrack, behaviour feature extraction and conservative suggestion rules are separate integration stages. The exact Claude reference ID goldfish-aivvq remains unresolved and is not claimed as included. The former full 454-image aquarium exam is not an independent v3 test after its video groups entered the new splits.
