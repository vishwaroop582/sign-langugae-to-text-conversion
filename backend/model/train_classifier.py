"""
Train a RandomForest classifier on ASL alphabet (A-I, K-Y) using DATASET-2.
Excludes J and Z (motion-based) and numbers 0-9.
Saves model to backend/model/gesture_model.pkl if accuracy >= 85%.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score
from tqdm import tqdm
import joblib
import mediapipe as mp

from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from mediapipe_utils import initialize_hand_detector, normalize_landmarks, MODEL_PATH


LABELS = list("ABCDEFGHIKLMNOPQRSTUVWXY")  # Excludes J and Z


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _dataset_dir() -> Path:
    return _project_root() / "DATASET-2"


def _collect_image_paths(dataset_dir: Path) -> List[Tuple[str, Path]]:
    paths: List[Tuple[str, Path]] = []
    for label in LABELS:
        label_dir = dataset_dir / label
        if not label_dir.exists() or not label_dir.is_dir():
            continue
        for img_path in label_dir.glob("*.jpg"):
            paths.append((label, img_path))
    return paths


_trainer_detector = None


def _get_trainer_detector() -> vision.HandLandmarker:
    global _trainer_detector
    if _trainer_detector is None:
        base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.IMAGE,
            num_hands=1,
            min_hand_detection_confidence=0.05,
            min_hand_presence_confidence=0.05,
            min_tracking_confidence=0.05
        )
        _trainer_detector = vision.HandLandmarker.create_from_options(options)
    return _trainer_detector


def _extract_features(image_path: Path) -> List[float] | None:
    image = cv2.imread(str(image_path))
    if image is None:
        return None

    # Stronger preprocessing: resize + contrast/brightness enhancement
    image = cv2.resize(image, (512, 512), interpolation=cv2.INTER_CUBIC)
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l = clahe.apply(l)
    lab = cv2.merge((l, a, b))
    image = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    image = cv2.convertScaleAbs(image, alpha=1.2, beta=15)

    detector = _get_trainer_detector()
    rgb_frame = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
    result = detector.detect(mp_image)

    if not result.hand_landmarks:
        return None

    hand_landmarks = result.hand_landmarks[0]
    landmarks = [[lm.x, lm.y, lm.z] for lm in hand_landmarks]

    normalized = normalize_landmarks(landmarks)
    return normalized


def train_model() -> None:
    dataset_dir = _dataset_dir()
    if not dataset_dir.exists():
        print(f"❌ Dataset not found at {dataset_dir}")
        return

    if not initialize_hand_detector():
        print("❌ MediaPipe hand detector initialization failed")
        return

    image_paths = _collect_image_paths(dataset_dir)
    if not image_paths:
        print("❌ No images found in DATASET-2 for selected labels")
        return

    features: List[List[float]] = []
    targets: List[str] = []
    extracted_counts = {label: 0 for label in LABELS}
    total_counts = {label: 0 for label in LABELS}

    print(f"📦 Found {len(image_paths)} images. Extracting landmarks...")
    for label, img_path in tqdm(image_paths, desc="Extracting", unit="img"):
        total_counts[label] += 1
        vec = _extract_features(img_path)
        if vec is None:
            continue
        features.append(vec)
        targets.append(label)
        extracted_counts[label] += 1

    if not features:
        print("❌ No valid samples after landmark extraction")
        return

    # Report extraction success rate per label
    print("📊 Extraction summary (label: extracted/total):")
    for label in LABELS:
        if total_counts[label] > 0:
            print(f"  {label}: {extracted_counts[label]}/{total_counts[label]}")

    # Build label mapping from labels with at least one sample
    label_counts = {label: targets.count(label) for label in LABELS}
    used_labels = [label for label in LABELS if label_counts[label] > 0]

    if len(used_labels) < len(LABELS):
        missing = [label for label in LABELS if label_counts[label] == 0]
        print(f"⚠️ Missing samples for labels: {missing}")

    label_to_idx = {label: idx for idx, label in enumerate(used_labels)}
    y = np.array([label_to_idx[label] for label in targets], dtype=np.int64)
    X = np.array(features, dtype=np.float32)

    # Ensure classes with a single sample are kept in training
    single_class_indices = [i for i, label in enumerate(targets) if label_counts[label] == 1]
    remaining_indices = [i for i in range(len(targets)) if i not in single_class_indices]

    if remaining_indices:
        X_rem = X[remaining_indices]
        y_rem = y[remaining_indices]
        n_samples = len(y_rem)
        n_classes = len(set(y_rem))

        if n_samples < n_classes * 2:
            print("❌ Not enough samples per class for train/test split.")
            return

        min_test_size = n_classes / n_samples
        test_size = max(0.2, min_test_size)

        X_train, X_test, y_train, y_test = train_test_split(
            X_rem, y_rem, test_size=test_size, random_state=42, stratify=y_rem
        )
    else:
        X_train, X_test, y_train, y_test = np.empty((0, X.shape[1])), np.empty((0, X.shape[1])), np.array([]), np.array([])

    if single_class_indices:
        print("⚠️ Classes with a single sample will be kept in training only.")
        X_train = np.vstack([X_train, X[single_class_indices]]) if X_train.size else X[single_class_indices]
        y_train = np.concatenate([y_train, y[single_class_indices]]) if y_train.size else y[single_class_indices]

    clf = RandomForestClassifier(
        n_estimators=200,
        random_state=42,
        n_jobs=-1
    )

    print("🧠 Training RandomForest...")
    clf.fit(X_train, y_train)

    print("🧪 Evaluating...")
    if X_test.size == 0:
        print("❌ No test samples available. Unable to evaluate accuracy.")
        return

    y_pred = clf.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    print(f"✅ Accuracy: {acc:.4f}")
    report_labels = sorted(set(y_test))
    report_names = [used_labels[i] for i in report_labels]
    print(classification_report(y_test, y_pred, labels=report_labels, target_names=report_names, zero_division=0))

    if acc < 0.85:
        print("⚠️ Accuracy below 85%. Model not saved. Collect more data or adjust model.")
        return

    model_path = Path(__file__).resolve().parent / "gesture_model.pkl"
    payload = {
        "model": clf,
        "labels": used_labels
    }
    joblib.dump(payload, model_path)
    print(f"✅ Model saved to {model_path}")


if __name__ == "__main__":
    train_model()
