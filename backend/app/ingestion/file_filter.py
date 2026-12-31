"""What never gets stored or analysed: dependencies, build output, binaries, secrets."""
from pathlib import PurePosixPath

SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build", "site-packages",
             "target", "out", ".gradle", ".idea", ".next", "coverage", "bower_components", ".mvn"}
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".zip", ".gz", ".exe", ".dll", ".so",
                 ".pyc", ".db", ".sqlite", ".mp4", ".pem", ".key",
                 ".h5", ".hdf5", ".pkl", ".pickle", ".pt", ".pth", ".onnx", ".pb", ".tflite", ".joblib", ".npy", ".npz",
                 ".parquet", ".bin", ".7z", ".tar", ".rar", ".mov", ".avi", ".mp3", ".wav", ".webp", ".bmp", ".tiff", ".ico"}


def excluded(name: str) -> bool:
    path = PurePosixPath(name)
    return bool(SKIP_DIRS & set(path.parts[:-1])) or path.suffix.lower() in SKIP_SUFFIXES \
        or path.name == ".env" or path.name.startswith(".env.")  # never store secrets
