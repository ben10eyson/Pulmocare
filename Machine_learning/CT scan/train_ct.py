import os
import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.applications import EfficientNetB0
from tensorflow.keras.applications.efficientnet import preprocess_input
from tensorflow.keras.layers import Dense, GlobalAveragePooling2D, Dropout
from tensorflow.keras.models import Model
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.callbacks import ModelCheckpoint, EarlyStopping

# ===============================
# DATASET PATH
# ===============================

DATASET_PATH = r"C:\Users\joshi\Desktop\pulmocare app\Dataset\CT scan data"

# ===============================
# PARAMETERS
# ===============================

IMG_SIZE = 224
BATCH_SIZE = 16
EPOCHS = 30

# ===============================
# DATA AUGMENTATION
# ===============================

datagen = ImageDataGenerator(
    preprocessing_function=preprocess_input,
    validation_split=0.2,

    rotation_range=20,
    width_shift_range=0.1,
    height_shift_range=0.1,

    zoom_range=0.2,
    horizontal_flip=True,

    fill_mode="nearest"
)

# ===============================
# TRAIN GENERATOR
# ===============================

train_generator = datagen.flow_from_directory(
    DATASET_PATH,
    target_size=(IMG_SIZE, IMG_SIZE),
    batch_size=BATCH_SIZE,
    class_mode="categorical",
    subset="training"
)

# ===============================
# VALIDATION GENERATOR
# ===============================

val_generator = datagen.flow_from_directory(
    DATASET_PATH,
    target_size=(IMG_SIZE, IMG_SIZE),
    batch_size=BATCH_SIZE,
    class_mode="categorical",
    subset="validation"
)

print("Class mapping:", train_generator.class_indices)

# ===============================
# LOAD PRETRAINED EfficientNet
# ===============================

base_model = EfficientNetB0(
    weights="imagenet",
    include_top=False,
    input_shape=(IMG_SIZE, IMG_SIZE, 3)
)

# Freeze base model layers
for layer in base_model.layers:
    layer.trainable = False

# ===============================
# CLASSIFIER HEAD
# ===============================

x = base_model.output
x = GlobalAveragePooling2D()(x)

x = Dense(128, activation="relu")(x)
x = Dropout(0.3)(x)

output = Dense(3, activation="softmax")(x)

model = Model(inputs=base_model.input, outputs=output)

# ===============================
# COMPILE MODEL
# ===============================

model.compile(
    optimizer=Adam(learning_rate=0.0001),
    loss="categorical_crossentropy",
    metrics=["accuracy"]
)

model.summary()

# ===============================
# CALLBACKS
# ===============================

checkpoint = ModelCheckpoint(
    "best_ct_model.h5",
    monitor="val_accuracy",
    save_best_only=True,
    verbose=1
)

early_stop = EarlyStopping(
    monitor="val_loss",
    patience=6,
    restore_best_weights=True
)

# ===============================
# TRAIN MODEL
# ===============================

history = model.fit(
    train_generator,
    validation_data=val_generator,
    epochs=EPOCHS,
    callbacks=[checkpoint, early_stop]
)

# ===============================
# SAVE FINAL MODEL
# ===============================

model.save("ct_efficientnet_model.h5")

print("\nModel saved successfully as ct_efficientnet_model.h5")