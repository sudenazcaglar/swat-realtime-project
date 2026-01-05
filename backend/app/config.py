from __future__ import annotations
from pathlib import Path
from datetime import datetime

# Proje dizinleri ve dosya yolları
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"

CSV_FILENAME = "swat_clean_stage4.csv"
MODEL_FILENAME = "vae_lstm_swat_stage4.pt"

CSV_PATH = DATA_DIR / CSV_FILENAME
MODEL_PATH = MODELS_DIR / MODEL_FILENAME


# ===========================
# Sensör hata istatistikleri
# ===========================
# Modelin sensör bazında hata istatistiklerini içeren JSON dosyası
SENSOR_STATS_FILENAME = "sensor_error_stats_v05.json"
SENSOR_STATS_PATH = MODELS_DIR / SENSOR_STATS_FILENAME

# Z-skor tabanlı seviye eşikleri
Z_WARNING: float = 2.0    # 2'den büyükse warning
Z_CRITICAL: float = 3.0   # 3'den büyükse critical

# Z-skorunu 0–1 aralığına sıkıştırmak için kabul edilen üst sınır
Z_MAX_FOR_INTENSITY: float = 5.0  # 5 ve üzerini "1.0" kabul et


# ===================
# Veri seti ayarları
# ===================
# Veri setindeki etiket kolon adı
LABEL_COL = "label"

def infer_feature_cols_from_csv(
    csv_path: Path,
    label_col: str = LABEL_COL,
    sample_rows: int | None = 2000,
) -> list[str]:
    """
    Model girişinde kullanılacak sayısal feature kolonlarını CSV'den çıkarır.
    Label kolonu hariç tutulur.
    """
    import pandas as pd

    if sample_rows is None:
        df = pd.read_csv(csv_path)
    else:
        df = pd.read_csv(csv_path, nrows=sample_rows)

    assert label_col in df.columns, f"{label_col} kolonu {csv_path.name} içinde bulunamadı."

    features_all = df.drop(columns=[label_col])
    numeric_cols = features_all.select_dtypes(include=["number"]).columns.tolist()

    if not numeric_cols:
        raise ValueError(
            f"{csv_path.name} içinde numeric kolon bulunamadı."
        )

    return numeric_cols


FEATURE_COLS: list[str] = infer_feature_cols_from_csv(CSV_PATH, LABEL_COL)
N_FEATURES: int = len(FEATURE_COLS)


# ==========================
# Pencereleme parametreleri
# ==========================
WINDOW_SIZE: int = 120
STRIDE: int = 1


# ===============
# StandardScaler
# ===============
# Eğitimde kullanılan scalerı yükle
USE_SCALER: bool = True

SCALER_FILENAME = "scaler_stage4.pkl"
SCALER_PATH = MODELS_DIR / SCALER_FILENAME

# SCALER_PATH yoksa CSV'den çalıştır
RECOMPUTE_SCALER_FROM_CSV_IF_MISSING: bool = True


# ===========================
# Model input normalizasyonu
# ===========================
# Eğitimde kullanılan pencere bazlı normalizasyon ayarı
APPLY_WINDOW_NORM: bool = True
WINDOW_NORM_EPS: float = 1e-6
ANOMALY_THRESHOLD: float = 0.005


# ==========================
# Replay (akış simülasyonu)
# ==========================
# CSV'de zaman bilgisi varsa bu kolon kullanılır yoksa kendisi üretir
TIMESTAMP_COL: str | None = "timestamp"

# TIMESTAMP_COL = None ise:
USE_SYNTHETIC_TIME: bool = False
START_DATETIME: datetime = datetime(2015, 1, 1, 0, 0, 0)
STEP_SECONDS: float = 1.0

DEFAULT_SPEED: float = 1.0

START_ROW: int = 0
END_ROW: int | None = None
