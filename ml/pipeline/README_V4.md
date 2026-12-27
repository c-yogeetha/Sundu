# Sundu V4 — aquarium-oriented detector training

## Goals

V4 targets the failure modes seen in Sundu's aquarium demos:

- Single goldfish/Betta in clear and cluttered tanks.
- Small, distant fish and fish schools.
- Fish partly hidden by plants, decorations or other fish.
- Hard negatives such as jellyfish, crabs, shrimp, starfish, glare-like highlights and non-fish shapes.
- Better box localization and a measurable accuracy/CPU-latency trade-off.

No model can guarantee perfect detection on every unseen aquarium. The release gate is a held-out benchmark, with explicit no-fish false-alarm measurements.

## Data strategy

The Kaggle notebook sundu_v4_kaggle.ipynb assembles:

1. Existing Sundu V2 data and the 638-image Aquarium QLNY / Roboflow 100 mirror used for V3. Preserve the V3 split/provenance logic from prepare_v3.py.
2. moondream/brackish_underwater from Hugging Face: 9,967 train, 1,239 valid and 1,238 test frames. fish and small_fish become class 0. Crab, jellyfish, shrimp and starfish boxes are removed but their images remain as hard negatives. Dataset card specifies CC BY 4.0 and documents normalized XYXY boxes. Cite Pedersen et al., CVPR 2019 Workshop and the dataset card.
3. Optional user-verified fish-free aquarium videos. prepare_video_negatives_v4.py samples these at 1 FPS and splits whole videos (not adjacent frames) across train/validation/test. Only genuinely fish-free clips may be used; one unlabelled fish in a frame becomes a false-negative label.
4. Optional Roboflow Universe sources with CC BY 4.0: Goldfish Dataset v1 (goldfish-specific) and 10 Species Fish v2 (includes Goldfish and Betta). Download requires the user's Roboflow API key stored as a Kaggle Secret named ROBOFLOW_API_KEY; the key is never embedded in code or committed.

All fish species collapse to one detection class. Non-fish annotations are not positive targets. Images with no fish retain empty label files. Exact image duplicates are removed across splits, but source-level video splits must be preserved and near-duplicate leakage still needs manual review.

Do not train on the final Sundu demonstration videos. They are held-out release tests. Do not treat every detector miss as a confirmed negative; only verified fish-free frames can be promoted to hard-negative training data.

## Model strategy

Train two candidates sequentially on Kaggle GPU:

- v3_yolo11n: fine-tune from the current verified Sundu V3 best.pt checkpoint.
- yolo11s: an independent capacity/accuracy comparison from official pretrained weights.

Initial settings: 896-pixel input (helps small fish), AdamW, moderate mosaic/multi-scale augmentation, 60 epochs with patience 12, automatic batch selection from Kaggle GPU VRAM. Recovery checkpoints are copied to /kaggle/working/sundu_v4_recovery/ each model-save callback. Resume with --resume-last after a session restart.

The export is ONNX at the trained input size. OnnxFishDetector reads its fixed input shape from the ONNX graph, so it can accept 640 or 896. Benchmark the final model on the intended Altare CPU allocation before choosing the larger candidate.

## Evaluation policy

- Validation selects model and confidence threshold.
- Independent test is evaluated once after selection; do not tune on test.
- Report box precision, recall, mAP50, mAP50-95, image-level fish recall and fish-free false-alarm rate.
- Review small-fish recall and false positives on jellyfish/other aquatic animals.
- Separately review the held-out goldfish, Betta, plants, decorations, glare, bubbles and completely fish-free Sundu clips.
- Verify PyTorch vs ONNX parity and measure CPU latency and peak memory before release.

## Tracking is a separate stage

V3 currently emits frame-scoped detections at a sampling rate; it does not implement ByteTrack. A model alone cannot guarantee a bounding box stays visible between sampled frames or preserves a fish's identity during motion/occlusion. After selecting V4, integrate and benchmark a tracker (ByteTrack or another tested multi-object tracker), add short occlusion recovery and bounded interpolation, and ensure stale boxes disappear when an object leaves the frame.

## Run

Open sundu_v4_kaggle.ipynb in Kaggle, attach the existing Sundu dataset input, enable GPU and Internet, then run top to bottom. Optional Roboflow data is added through a Kaggle Secret, never a hard-coded key.

## Production rule

V3 remains the production rollback model until the V4 candidate passes the independent test, held-out real-video tests, exact ONNX runtime test, Altare CPU latency/memory checks, and tracker integration tests. Training completion alone does not approve deployment.
