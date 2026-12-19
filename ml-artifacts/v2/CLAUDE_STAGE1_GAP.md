# Claude handoff — Stage 1 acceptance gap (checked 19 Dec 2026)

## Status: Stage 1 is NOT complete against the updated Claude definition

The current v2 training run did complete both YOLO model trainings (100 epochs each), model comparison, ONNX export, runtime parity checks and packaging. However, the dataset manifest does not show the three specific held-out Stage 1 judge datasets required by the updated Claude plan:

1. Roboflow goldfish-e66xa
2. Roboflow goldfish-aivvq
3. The public Aquarium set

The actual ml-artifacts/v2/dataset_manifest.csv records:

| Source in the v2 manifest | Split | Images |
|---|---|---:|
| kaggle_fish_13species | train / val / test | 2,460 total (1,967 / 247 / 246) |
| kaggle_deepfish | train / val / test | 617 total (493 / 62 / 62) |
| hf_peixos_fish | train / val / test | 346 total (276 / 35 / 35) |
| hf_aquarium_qlnqy | exam only | 454 |

The existing 454-image hf_aquarium_qlnqy exam split is a separate Hugging Face/Roboflow-100-labelled source in the manifest. The evidence does not establish that it is the same dataset as Claude's specifically named public Aquarium judge set. The two explicitly named Roboflow goldfish datasets are absent from the manifest. Therefore, do not claim that the updated Stage 1 judge was run or passed.

## Stage 1 optional extra check

Claude also mentioned two already-labelled Fraunhofer HHI tank videos (101 frames each). The plan called these an optional extra check, reported separately and not counted toward pass/fail. They were not run in this v2 training package. The Claude note says their dataset page indicates no licence and asks that the authors' paper be cited; confirm permitted use/attribution before using them.

## Stage 2 is also still outstanding

Claude's updated Stage 2 says: once Stage 1 works, move the three judge datasets into training and retrain the final model on all data. The current v2 models were trained on the current train split and evaluated on the current 454-image exam split; they were not retrained with those three named judge datasets moved into teaching. This is an initial candidate, not the final Stage 2 model under that plan.

## Quality warning from the current candidate

Selected YOLO11n:
- ordinary test split (343 images): mAP50 0.8795, mAP50–95 0.5152.
- current 454-image hf_aquarium_qlnqy exam: mAP50 0.2285, mAP50–95 0.1103.
- at confidence 0.30: exam precision 0.3296, recall 0.2465 and false-alarm rate 0.7467 on 304 negative exam images.

This domain-shift result is weak. The ONNX/PyTorch and worker-decoder parity tests establish decoding consistency, not detector accuracy.

## Exact work requested from Claude

1. Update Notebook 1's source recipe to fetch and hold out the exact three Stage 1 judge datasets by their named source IDs, inspect each dataset's class mapping and licence, and produce a manifest that proves those exact sources were never included in training/validation/test teaching splits.
2. Make the judge logic treat fish images as positives and images containing only non-fish animals (for example jellyfish or penguins) as negative/no-fish images, as the Claude plan specifies.
3. Run the Stage 1 evaluation and report separate per-source and aggregate metrics, including false alarms on negative-only images. Do not use synthetic/made-up data as evidence of a real Kaggle run.
4. Only after Stage 1 passes, move those three datasets into the training pool and run the final Stage 2 retraining. Keep Stage 1 metrics as the honest pre-retraining estimate and label Stage 2 as trained on all data.
5. Decide how to address the poor current aquarium generalisation before calling any model production-ready.
6. Treat the Fraunhofer HHI clips as optional and separate; check licence/attribution requirements before use.

Until those steps are completed, describe ml-artifacts/v2 as a trained ONNX research candidate and not as completion of Claude's updated Stage 1/Stage 2 acceptance plan.
