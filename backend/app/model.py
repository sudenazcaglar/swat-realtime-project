import numpy as np
import pandas as pd
import torch
import json
import torch.nn as nn
from pathlib import Path
from sklearn.preprocessing import StandardScaler

from .config import (
    MODEL_PATH,
    CSV_PATH,
    FEATURE_COLS,
    N_FEATURES,
    WINDOW_SIZE,
    USE_SCALER,
    SCALER_PATH,
    RECOMPUTE_SCALER_FROM_CSV_IF_MISSING,
    LABEL_COL,
    ANOMALY_THRESHOLD,
    SENSOR_STATS_PATH,
    Z_WARNING,
    Z_CRITICAL,   
    Z_MAX_FOR_INTENSITY,
    APPLY_WINDOW_NORM,
    WINDOW_NORM_EPS,
)


# PyTorch modeli için kullanılacak cihaz seçimi.
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


# =================
# VAELSTM mimarisi
# =================
class VAELSTMv2(nn.Module):
    def __init__(self, input_dim, hidden_dim, latent_dim, num_layers=2, dropout=0.1):
        super(VAELSTMv2, self).__init__()

        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.latent_dim = latent_dim
        self.num_layers = num_layers

        # Encoder LSTM
        self.encoder_lstm = nn.LSTM(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )

        # Latent space parametreleri
        self.fc_mu = nn.Linear(hidden_dim, latent_dim)
        self.fc_logvar = nn.Linear(hidden_dim, latent_dim)

        # Decoder LSTM
        self.decoder_lstm = nn.LSTM(
            input_size=latent_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )

        # Reconstruction çıkışı
        self.fc_out = nn.Linear(hidden_dim, input_dim)

    def encode(self, x):
        """Encoder: girdi sekansından mu ve logvar üretir."""
        _, (h_n, _) = self.encoder_lstm(x)  # h_n: (num_layers, batch, hidden_dim)
        h_last = h_n[-1]                    # (batch, hidden_dim)

        mu = self.fc_mu(h_last)
        logvar = self.fc_logvar(h_last)
        return mu, logvar

    def reparameterize(self, mu, logvar):
        """VAE reparameterization hilesi ile z örnekler."""
        std = torch.exp(0.5 * logvar)
        eps = torch.randn_like(std)
        return mu + eps * std

    def decode(self, z, seq_len):
        """Decoder: z'den seq_len uzunluğunda reconstruction üretir."""
        z_seq = z.unsqueeze(1).repeat(1, seq_len, 1)   # (batch, seq_len, latent_dim)
        dec_out, _ = self.decoder_lstm(z_seq)          # (batch, seq_len, hidden_dim)
        recon = self.fc_out(dec_out)                   # (batch, seq_len, input_dim)
        return recon

    def forward(self, x):
        """İleri geçiş: encode -> reparameterize -> decode."""
        batch_size, seq_len, _ = x.size()
        mu, logvar = self.encode(x)
        z = self.reparameterize(mu, logvar)
        recon = self.decode(z, seq_len)
        return recon, mu, logvar


# ============================
# Scaler yükleme ve oluşturma
# ============================
def load_or_fit_scaler() -> StandardScaler | None:
    if USE_SCALER and SCALER_PATH.exists():
        print(f"[Scaler] Loading from {SCALER_PATH}")
        import joblib
        return joblib.load(SCALER_PATH)

    if USE_SCALER and RECOMPUTE_SCALER_FROM_CSV_IF_MISSING:
        print("[Scaler] Fitting new scaler from CSV…")
        df = pd.read_csv(CSV_PATH)
        if LABEL_COL in df.columns:
            df = df.drop(columns=[LABEL_COL])

        scaler = StandardScaler()
        scaler.fit(df[FEATURE_COLS].values)
        return scaler

    print("[Scaler] Scaler disabled.")
    return None


# ================================
# Sensör istatistiklerini yükleme
# ================================
# Bu dosya sensör reconstruction error dağılım bilgilerini (mean/std)
# içerir. Anomali skoruna ek olarak "hangi sensör ne kadar saptı?" bilgisini
# üretmekte kullanılır.
def load_sensor_stats(path: Path) -> dict | None:
    """
    Sensör hata istatistiklerini JSON dosyasından okur.
    Dosya bulunamazsa veya okunamazsa None döner.
    """
    if not path.exists():
        print(f"[SensorStats] Uyarı: Dosya bulunamadı: {path}")
        return None

    try:
        with path.open("r") as f:
            data = json.load(f)
        print(f"[SensorStats] Yüklendi: {path}")
        return data
    except Exception as e:
        print(f"[SensorStats] Okuma hatası: {e}")
        return None


# =========================
# Model state_dict yükleme
# =========================
def load_torch_model(model_path: Path) -> nn.Module:
    if not model_path.exists():
        raise FileNotFoundError(f"Model dosyası bulunamadı: {model_path}")

    print(f"[Model] Loading PyTorch state_dict: {model_path}")
    state = torch.load(model_path, map_location=DEVICE)

    # state_dict bekliyoruz (OrderedDict)
    if not isinstance(state, dict):
        raise TypeError(
            f"Beklenen state_dict (dict/OrderedDict) ama {type(state)} geldi. "
        )

    # Eğitimde kullanılan mimari hiperparametreleri
    hidden_dim = 128
    latent_dim = 64
    num_layers = 2
    dropout = 0.1

    model = VAELSTMv2(
        input_dim=N_FEATURES,
        hidden_dim=hidden_dim,
        latent_dim=latent_dim,
        num_layers=num_layers,
        dropout=dropout,
    ).to(DEVICE)

    # strict=False: state_dict ile model tanımı tam uyuşmuyorsa uyarı vererek devam eder.
    missing, unexpected = model.load_state_dict(state, strict=False)
    if missing:
        print("[Model] Warning: Missing keys in state_dict:", missing)
    if unexpected:
        print("[Model] Warning: Unexpected keys in state_dict:", unexpected)

    model.eval()
    return model


# =====================
# Ana inference sınıfı
# =====================
# Bu sınıf streaming ile gelen satırları pencere buffer'ında
# biriktirir. Pencere dolduğunda reconstruction error tabanlı anomali skoru
# üretir ve sensör bazında sapma özetlerini döndürür.
class SwatVaeLstmModel:
    def __init__(self):
        self.model = load_torch_model(MODEL_PATH)
        self.scaler = load_or_fit_scaler()

        self.feature_cols = FEATURE_COLS
        self.window_size = WINDOW_SIZE
        self.buffer: list[list[float]] = []

        # Sensör hata istatistikleri
        self.sensor_stats: dict | None = load_sensor_stats(SENSOR_STATS_PATH)

    # Pencere güncelleme
    def update_window(self, row: dict):
        x = [float(row[col]) for col in self.feature_cols]
        self.buffer.append(x)
        if len(self.buffer) > self.window_size:
            self.buffer.pop(0)

    def ready(self) -> bool:
        return len(self.buffer) == self.window_size

    # Anomaly scoring
    @torch.no_grad()
    def predict(self):
        """
        Reconstruction error tabanlı anomali tahmini üretir.
        """

        # Pencere: (seq_len, feat)
        window = np.array(self.buffer, dtype=np.float32)  # (seq_len, feat)

        # 1) Global scaler
        if self.scaler is not None:
            window = self.scaler.transform(window)

        # 2) Per-window z-score normalizasyonu
        if APPLY_WINDOW_NORM:
            mean = window.mean(axis=0, keepdims=True)
            std = window.std(axis=0, keepdims=True, ddof=1) + WINDOW_NORM_EPS
            window = (window - mean) / std

        # 3) PyTorch tensöre çevir ve modele ver
        x = torch.tensor(window, dtype=torch.float32, device=DEVICE).unsqueeze(0)

        recon, mu, logvar = self.model(x)

        # Pencere genel reconstruction error (MSE)
        sq_err = (x - recon) ** 2
        mse = torch.mean(sq_err).item()

        anomaly_score = float(mse)
        is_attack = anomaly_score > ANOMALY_THRESHOLD

        # Sensör bazlı error: zaman ve batch üzerinden ortalama
        per_feat_mse_t = sq_err.mean(dim=(0, 1))  # (feat,)
        per_feat_mse = per_feat_mse_t.detach().cpu().numpy()

        per_feature_error: dict[str, float] = {}
        per_feature_z: dict[str, float] = {}
        per_feature_flag: dict[str, str] = {}
        per_feature_intensity: dict[str, float] = {}

        if self.sensor_stats is not None:
            for i, col in enumerate(self.feature_cols):
                err_val = float(per_feat_mse[i])
                stats = self.sensor_stats.get(col)

                # İstatistiği olmayan sensörler için hesaplama yapılmaz.
                if not stats:
                    continue

                mu = float(stats.get("mean", 0.0))
                sigma = float(stats.get("std", 0.0))
                if sigma < 1e-8:
                    sigma = 1e-8

                z = (err_val - mu) / sigma

                if z >= Z_CRITICAL:
                    level = "critical"
                elif z >= Z_WARNING:
                    level = "warning"
                else:
                    level = "normal"

                # Pozitif z değerlerini 0–1 aralığına sıkıştırır.
                # Z_MAX_FOR_INTENSITY ve üzeri 1 kabul edilir.
                if z <= 0:
                    intensity = 0.0
                else:
                    intensity = min(z / Z_MAX_FOR_INTENSITY, 1.0)

                per_feature_error[col] = err_val
                per_feature_z[col] = float(z)
                per_feature_flag[col] = level
                per_feature_intensity[col] = float(intensity)

        return {
            "anomaly_score": anomaly_score,
            "is_attack": is_attack,
            # sensör bazlı bilgiler:
            "per_feature_error": per_feature_error,
            "per_feature_z": per_feature_z,
            "per_feature_flag": per_feature_flag,
            "per_feature_intensity": per_feature_intensity,
        }
