# Sundu v3 dataset preparation

This pipeline builds a single-class `fish` detector dataset for the existing Sundu YOLO/ONNX contract.

## Data and provenance

- Existing v2 dataset: mounted read-only from the private Kaggle input `Sundu dataset`.
- Additional public source: [Aquarium QLNY on Hugging Face](https://huggingface.co/datasets/LibreYOLO/aquarium-qlnqy), a 638-image YOLO-format mirror of Roboflow 100, CC BY 4.0. Cite the Roboflow 100 paper (Ciaglia et al., 2022; arXiv:2211.13523).
- The 454 source filenames in the existing Sundu aquarium exam all occur in the new 638-image mirror. The script excludes those duplicate HF copies and uses the existing annotated exam images once, splitting by normalized MOV-frame group after the v2 baseline has been recorded.
- Only the target `fish` class is retained from the seven HF classes. Other aquatic animals remain in the image with no target box. Missing/malformed labels cause an error instead of being silently treated as negatives.
- Training negatives from the previous aquarium exam are oversampled only in the training split; validation and test are not oversampled.

## Storage

Image files are symlinked from Kaggle Input and the HF download. The script writes rewritten target-only labels, a manifest, YAML and JSON report under `/kaggle/temp/sundu_v3_dataset`; it does not copy the original image payloads or mutate v2.

## Kaggle run

Download the source script from the feature branch and run:

```bash
python /kaggle/working/prepare_v3.py
```

Defaults expect the current Kaggle paths:
- `/kaggle/input/notebooks/cyogeetha/sundu-dataset/sundu_dataset`
- `/kaggle/temp/aquarium-qlnqy`

Review `report.json`, class counts, split counts and the manifest before training. The pre-v3 v2 baseline on the full 454-image exam remains the historical baseline; the v3 test split is a new group-held-out subset and must not be described as an independent evaluation on all 454 images.

## Current status

This PR adds the reproducible data-preparation pipeline only. It does not contain trained v3 weights or claim model-quality improvement. Training and artifact validation must be recorded separately after a real Kaggle run.
