import torch
import torchvision.models as models
import torch.nn as nn
from torchvision import transforms
from PIL import Image
import os

# -----------------------------
# Config
# -----------------------------

BASE_DIR = os.path.dirname(__file__)

MODEL_PATH = r"C:\Users\joshi\Desktop\pulmocare app\Backend\Machine learning\Xray\xray_model.pth"

ALLOWED_EXTENSIONS = {"jpg","jpeg","png"}

MAX_FILE_SIZE = 15 * 1024 * 1024

classes = ['COPD','NORMAL','PNEUMONIA']

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# -----------------------------
# Load Model
# -----------------------------

model = models.resnet18(weights=None)
model.fc = nn.Linear(model.fc.in_features,3)

model.load_state_dict(torch.load(MODEL_PATH, map_location=device, weights_only=True))

model = model.to(device)

model.eval()

# -----------------------------
# Transform
# -----------------------------

transform = transforms.Compose([
    transforms.Resize((224,224)),
    transforms.Grayscale(num_output_channels=3),
    transforms.ToTensor(),
    transforms.Normalize(
        [0.485,0.456,0.406],
        [0.229,0.224,0.225]
    )
])

# -----------------------------
# Validation
# -----------------------------

def allowed_file(filename):
    return "." in filename and filename.rsplit(".",1)[1].lower() in ALLOWED_EXTENSIONS

# -----------------------------
# Prediction Function
# -----------------------------

def predict_xray(image_path):

    if not os.path.exists(image_path):
        return {"success": False, "error": "File not found"}

    if not allowed_file(os.path.basename(image_path)):
        return {"success": False, "error": "Invalid file format"}

    if os.path.getsize(image_path) > MAX_FILE_SIZE:
        return {"success": False, "error": "File too large"}

    try:

        img = Image.open(image_path).convert("L").copy()

        img = transform(img).unsqueeze(0).to(device)

        with torch.no_grad():

            outputs = model(img)

            probs = torch.softmax(outputs,1)

            confidence, pred = torch.max(probs,1)

        return {
            "success": True,
            "prediction": classes[pred.item()],
            "confidence": float(confidence.item()),
            "probabilities": {
                classes[i]: float(probs[0][i].item())
                for i in range(len(classes))
            }
        }

    except Exception as e:

        return {"success": False, "error": str(e)}
# -----------------------------
# Sample Test (for local testing)
# -----------------------------

if __name__ == "__main__":

    sample_image = r"C:\Users\joshi\Desktop\pulmocare app\Backend\Machine learning\Xray\copd.png"

    result = predict_xray(sample_image)

    print("\nPrediction Result:")
    print(result)