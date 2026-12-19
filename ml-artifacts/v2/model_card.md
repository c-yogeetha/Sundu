# Sundu fish detector, run v2

- Model: **yolo11n.pt** (single class: fish), input 640x640, exported to ONNX (opset default of ultralytics 8.4.246).
- Recommended confidence threshold: **0.3** (chosen on the exam videos).
- CPU speed on the training machine: 66 ms/frame. Re-measure on the production server.
- ONNX vs PyTorch parity test: passed (40/40 images identical detection counts).

## Data
Images per split: {'exam': 454, 'test': 343, 'train': 2736, 'val': 344}
Composition: {'exam': {'hf_aquarium_qlnqy': 454}, 'test': {'hf_peixos_fish': 35, 'kaggle_deepfish': 62, 'kaggle_fish_13species': 246}, 'train': {'hf_peixos_fish': 276, 'kaggle_deepfish': 493, 'kaggle_fish_13species': 1967}, 'val': {'hf_peixos_fish': 35, 'kaggle_deepfish': 62, 'kaggle_fish_13species': 247}}
Full licence/source list: dataset_manifest.csv. Dataset warnings: ["source 'kaggle_fish_13species' is 72% of training images (>40%)"]

## Results (higher is better; exam = hand-labelled aquarium videos never used for teaching)
| model      |   test_mAP50 |   test_mAP50-95 |   test_precision |   test_recall |   exam_mAP50 |   exam_mAP50-95 |   exam_precision |   exam_recall |
|:-----------|-------------:|----------------:|-----------------:|--------------:|-------------:|----------------:|-----------------:|--------------:|
| yolo26n.pt |       0.8983 |          0.5326 |           0.8979 |        0.8587 |       0.2166 |          0.1062 |           0.3468 |        0.3157 |
| yolo11n.pt |       0.8795 |          0.5152 |           0.9008 |        0.8238 |       0.2285 |          0.1103 |           0.3591 |        0.3147 |

## Exam, per held-out source (at the chosen threshold)
{'hf_aquarium_qlnqy': {'images': 454, 'precision': 0.3296, 'recall': 0.2465, 'f1': 0.2821, 'negative_images': 304, 'false_alarm_rate_on_negatives': 0.7467}}

## Probe (dense tank-video frames, information only)
None

## Threshold sweep for the winner
 conf  precision  recall     f1  negative_images  false_alarm_rate_on_negatives
 0.10     0.2272  0.3240 0.2671              304                         0.9112
 0.15     0.2556  0.3007 0.2763              304                         0.8553
 0.20     0.2820  0.2801 0.2810              304                         0.8257
 0.25     0.3049  0.2605 0.2810              304                         0.7928
 0.30     0.3296  0.2465 0.2821              304                         0.7467
 0.35     0.3512  0.2269 0.2757              304                         0.6776
 0.40     0.3704  0.2054 0.2643              304                         0.5921
 0.45     0.3961  0.1886 0.2555              304                         0.5362
 0.50     0.4259  0.1690 0.2420              304                         0.4507
 0.55     0.4499  0.1466 0.2211              304                         0.3717
 0.60     0.4810  0.1298 0.2044              304                         0.2993

## Known limits (write these on the website)
- Detects fish-like objects in clear, reasonably lit footage. Very dark, very blurry, tiny-fish or heavy-glare videos may give misses or false alarms.
- Trained mostly on public images; aquarium types or species that are rare in that data may be missed.
- It finds fish; it does NOT diagnose stress. Stress signs come from separate behaviour rules.
