"""
Train a CNN classifier on ASL alphabet (A-I, K-Y) using DATASET-2.
Excludes J and Z (motion-based) and numbers 0-9.
Saves model to backend/model/gesture_model.keras if accuracy >= 85%.
"""

from __future__ import annotations

import json
from pathlib import Path

import tensorflow as tf

LABELS = list("ABCDEFGHIKLMNOPQRSTUVWXY")  # Excludes J and Z


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _dataset_dir() -> Path:
    return _project_root() / "DATASET-2"


def train_cnn() -> None:
    dataset_dir = _dataset_dir()
    if not dataset_dir.exists():
        print(f"❌ Dataset not found at {dataset_dir}")
        return

    img_size = (128, 128)
    batch_size = 32
    seed = 42

    train_ds = tf.keras.utils.image_dataset_from_directory(
        dataset_dir,
        labels="inferred",
        label_mode="int",
        class_names=LABELS,
        validation_split=0.2,
        subset="training",
        seed=seed,
        image_size=img_size,
        batch_size=batch_size,
        shuffle=True
    )

    val_ds = tf.keras.utils.image_dataset_from_directory(
        dataset_dir,
        labels="inferred",
        label_mode="int",
        class_names=LABELS,
        validation_split=0.2,
        subset="validation",
        seed=seed,
        image_size=img_size,
        batch_size=batch_size,
        shuffle=True
    )

    normalization_layer = tf.keras.layers.Rescaling(1.0 / 255)
    train_ds = train_ds.map(lambda x, y: (normalization_layer(x), y))
    val_ds = val_ds.map(lambda x, y: (normalization_layer(x), y))

    train_ds = train_ds.prefetch(tf.data.AUTOTUNE)
    val_ds = val_ds.prefetch(tf.data.AUTOTUNE)

    model = tf.keras.Sequential([
        tf.keras.layers.Conv2D(32, (3, 3), activation="relu", input_shape=img_size + (3,)),
        tf.keras.layers.MaxPooling2D(),
        tf.keras.layers.Conv2D(64, (3, 3), activation="relu"),
        tf.keras.layers.MaxPooling2D(),
        tf.keras.layers.Conv2D(128, (3, 3), activation="relu"),
        tf.keras.layers.MaxPooling2D(),
        tf.keras.layers.Dropout(0.3),
        tf.keras.layers.Flatten(),
        tf.keras.layers.Dense(256, activation="relu"),
        tf.keras.layers.Dropout(0.3),
        tf.keras.layers.Dense(len(LABELS), activation="softmax")
    ])

    model.compile(
        optimizer="adam",
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"]
    )

    callbacks = [
        tf.keras.callbacks.EarlyStopping(patience=5, restore_best_weights=True),
        tf.keras.callbacks.ReduceLROnPlateau(patience=2, factor=0.5)
    ]

    print("🧠 Training CNN...")
    history = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=20,
        callbacks=callbacks
    )

    val_acc = max(history.history.get("val_accuracy", [0.0]))
    print(f"✅ Best validation accuracy: {val_acc:.4f}")

    if val_acc < 0.85:
        print("⚠️ Accuracy below 85%. Model not saved. Collect more data or adjust model.")
        return

    model_path = Path(__file__).resolve().parent / "gesture_model.keras"
    labels_path = Path(__file__).resolve().parent / "gesture_labels.json"

    model.save(model_path)
    with open(labels_path, "w") as f:
        json.dump(LABELS, f)

    print(f"✅ Model saved to {model_path}")
    print(f"✅ Labels saved to {labels_path}")


if __name__ == "__main__":
    train_cnn()
