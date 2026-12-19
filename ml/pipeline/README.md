# Sundu v3 dataset preparation and training

This pipeline builds and fine-tunes a single-class `fish` detector while preserving the existing Sundu v2 model contract.

## Data and provenance

- Existing v2 dataset: mounted read-only from the private Kaggle input `Sundu dataset`.
- Additional public source: [Aquarium QLNY on Hugging Face](https://huggingface.co/datasets/LibreYOLO/aquarium-qlnqy), a 638-image YOLO-format mirror of Roboflow 100, CC BY 4.0. Cite the Roboflow 100 paper (Ciaglia et al., 2022; arXiv:2211.13523).
- All 454 source filenames in the existing Sundu aquarium exam occur in the new 638-image mirror. The builder excludes those duplicate HF copies and uses the existing annotated exam images once, splitting them by normalized MOV-frame group after the v2 baseline has been recorded.
- Only the target `fish` class is retained from the seven HF classes. Other aquatic animals remain in the image with no target box. Missing/malformed labels cause an error instead of being silently treated as negatives.
- Training negatives from the previous aquarium exam are oversampled only in the training split; validation and test are not oversampled.

## Storage

Image files are symlinked from Kaggle Input and the HF download. The builder writes target-only labels, file lists, a manifest, YAML and JSON report under `/kaggle/temp/sundu_v3_dataset`; it does not copy the original image payloads or mutate v2.

## Kaggle run

Download `prepare_v3.py`, `train_v3.py`, and `evaluate_v3.py` from this feature branch into `/kaggle/working`.

Prepare and inspect the dataset:

```bash
python /kaggle/working/prepare_v3.py
```

Defaults expect:
- `/kaggle/input/notebooks/cyogeetha/sundu-dataset/sundu_dataset`
- `/kaggle/temp/aquarium-qlnqy`

Review `report.json`, class mapping, group splits and negative/positive counts before training. Then warm-start one YOLO11n from the verified v2 checkpoint:

```bash
python /kaggle/working/train_v3.py \
  --data /kaggle/temp/sundu_v3_dataset/data.yaml \
  --weights /kaggle/temp/sundu-v2-best.pt \
  --run-dir /kaggle/working/sundu_v3_runs \
  --recovery-dir /kaggle/working/sundu_v3_recovery
```

The default training configuration mirrors the current controlled run: 40 maximum epochs, patience 10, 640 resolution, batch 16, one T4 GPU (device 0), four workers, AdamW with `lr0=0.001`, moderate augmentation, no image caching, and a checkpoint-recovery callback that copies `best.pt` and `last.pt` every five epochs. Adjust paths/parameters only after checking the Kaggle session and available disk.

## Evaluation rules

- Record v2 metrics on the new group-held-out test split before v3 training.
- Select the confidence threshold using validation only; do not tune on the held-out test split.
- Report precision, recall, mAP50, mAP50–95, positive-image detection rate and negative-only false-alarm rate.
- The full 454-image exam result is the historical v2 baseline. Since some of those frames enter v3 training, do not report the full 454-image exam as an independent v3 test.
- The unresolved Claude ID `goldfish-aivvq` must remain disclosed until its exact source/export is verified. Do not silently substitute another project.

After training, evaluate the model. The evaluator chooses its operating threshold using validation only, then reports the independent test metrics and negative-only image false-alarm rate at that threshold:

```bash
python /kaggle/working/evaluate_v3.py \
  --weights /kaggle/working/sundu_v3_runs/yolo11n_aquarium_hardneg_40e/weights/best.pt \
  --data /kaggle/temp/sundu_v3_dataset/data.yaml \
  --output /kaggle/working/sundu_v3_evaluation
```

## Current status

This PR contains the reproducible dataset builder, provenance notes and v3 training runner. The current v3 training run is in progress in Kaggle; no final v3 weights, metrics or ONNX compatibility are claimed in this PR yet. Add validated artifacts and test results in a follow-up commit/PR after the run finishes.
