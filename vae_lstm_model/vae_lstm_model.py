import numpy as np
import pandas as pd

from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score, average_precision_score

# KS-test
try:
    from scipy.stats import ks_2samp
    SCIPY_OK = True
except Exception:
    SCIPY_OK = False
    print("scipy yok: KS için numpy approx kullanılacak.")

# ================
# Veri Yükleme
# ================
# csv_path: Normal + Attack karışık dosya
# normal_csv_path: Sadece normal örneklerden oluşan dosya
csv_path = "/content/drive/MyDrive/swat_clean_stage4.csv"
normal_csv_path = "/content/drive/MyDrive/swat_normal_clean_stage4.csv"

df = pd.read_csv(csv_path)
df_normal = pd.read_csv(normal_csv_path)

print("df shape:", df.shape)
print("df_normal shape:", df_normal.shape)

# =================================
# 1) Kolon adlarını normalize etme
# =================================
def normalize_colnames(columns):
    return [c.strip().replace(" ", "_") for c in columns]

df.columns = normalize_colnames(df.columns)
df_normal.columns = normalize_colnames(df_normal.columns)

label_col_df = "label"
label_col_normal = "label"

# Label değerlerini ikili etikete dönüştürür
def map_label_to_binary(series):
    s = series.astype(str).str.strip().str.lower()
    s = s.str.replace(" ", "", regex=False)
    attack_tokens = {"attack", "1", "1.0", "true", "anomaly", "abnormal"}
    return np.where(s.isin(list(attack_tokens)), 1, 0).astype(np.int32)

df["y"] = map_label_to_binary(df[label_col_df])
df_normal["y"] = map_label_to_binary(df_normal[label_col_normal])

print("df y:", pd.Series(df["y"]).value_counts().to_dict())
print("df_normal y:", pd.Series(df_normal["y"]).value_counts().to_dict())

# ===========================================================
# 2) Ortak featureları seçme, numeric cast ve NaN temizliği
# ===========================================================
TIME_COL = "timestamp"

def pick_feature_cols(df_in, label_col, y_col="y"):
    return [
        c for c in df_in.columns
        if c.lower() not in (label_col.lower(), y_col.lower(), TIME_COL)
    ]

feat_cols_df = pick_feature_cols(df, label_col_df, "y")
feat_cols_normal = pick_feature_cols(df_normal, label_col_normal, "y")

# Eğitim ve test tarafında ortak olan feature seti kullanılır.
common_feats = sorted(list(set(feat_cols_df).intersection(set(feat_cols_normal))))
if not common_feats:
    raise ValueError("Ortak feature bulunamadı. Kolon isimlerini kontrol et.")

df = df[common_feats + ["y"]].copy()
df_normal = df_normal[common_feats + ["y"]].copy()

# Sayısal olmayan değerleri NaN'a çevirip daha sonra temizler.
for c in common_feats:
    df[c] = pd.to_numeric(df[c], errors="coerce")
    df_normal[c] = pd.to_numeric(df_normal[c], errors="coerce")

df = df.dropna(subset=common_feats).reset_index(drop=True)
df_normal = df_normal.dropna(subset=common_feats).reset_index(drop=True)

print("common_feats:", len(common_feats))
print("df:", df.shape, "df_normal:", df_normal.shape)

# ====================
# 3) Split Stratejisi
# ====================
# Train/Val: sadece normal veriden
# Test: karışık (normal + attack) dosyadan
train_ratio = 0.8
n_train = int(len(df_normal) * train_ratio)

df_train = df_normal.iloc[:n_train].copy()
df_val   = df_normal.iloc[n_train:].copy()
df_test  = df.copy()

assert df_train["y"].max() == 0 and df_val["y"].max() == 0, "Train/Val içinde attack var! df_normal yanlış."
print("Splits:", df_train.shape, df_val.shape, df_test.shape)

# ======================================================
# 4) Feature filtreleme (zero-var, high-corr, KS-shift)
# ======================================================
def drop_zero_variance_features(df_train, feats, var_thresh=1e-6):
    variances = df_train[feats].var(axis=0, ddof=0)
    keep = variances[variances > var_thresh].index.tolist()
    dropped = sorted(list(set(feats) - set(keep)))
    return keep, dropped

def drop_high_corr_features(df_train, feats, corr_thresh=0.95):
    corr = df_train[feats].corr().abs()
    upper = corr.where(np.triu(np.ones(corr.shape), k=1).astype(bool))
    to_drop = [col for col in upper.columns if any(upper[col] > corr_thresh)]
    keep = [c for c in feats if c not in to_drop]
    return keep, sorted(to_drop)

def ks_stat_numpy(a, b):
    a = np.asarray(a, dtype=float); b = np.asarray(b, dtype=float)
    a = a[~np.isnan(a)]; b = b[~np.isnan(b)]
    if len(a) == 0 or len(b) == 0: return np.nan
    a = np.sort(a); b = np.sort(b)
    data_all = np.sort(np.concatenate([a, b]))
    cdf_a = np.searchsorted(a, data_all, side="right") / len(a)
    cdf_b = np.searchsorted(b, data_all, side="right") / len(b)
    return float(np.max(np.abs(cdf_a - cdf_b)))

def drop_ks_shift_features(df_train, df_test_normal, feats, ks_thresh=0.25, max_samples=20000, seed=42):
    rng = np.random.default_rng(seed)
    n1 = min(len(df_train), max_samples)
    n2 = min(len(df_test_normal), max_samples)

    idx1 = rng.choice(len(df_train), size=n1, replace=False) if len(df_train) > n1 else np.arange(len(df_train))
    idx2 = rng.choice(len(df_test_normal), size=n2, replace=False) if len(df_test_normal) > n2 else np.arange(len(df_test_normal))

    a_df = df_train.iloc[idx1]
    b_df = df_test_normal.iloc[idx2]

    dropped = []
    ks_stats = {}
    for f in feats:
        a = a_df[f].values
        b = b_df[f].values
        if SCIPY_OK:
            try:
                stat = float(ks_2samp(a, b).statistic)
            except Exception:
                stat = ks_stat_numpy(a, b)
        else:
            stat = ks_stat_numpy(a, b)
        ks_stats[f] = stat
        if np.isfinite(stat) and stat > ks_thresh:
            dropped.append(f)

    keep = [f for f in feats if f not in dropped]
    return keep, sorted(dropped), ks_stats

feats = common_feats.copy()

# test-normal subset (etiketli; attack file içinde y==0 olanlar)
df_test_normal = df_test[df_test["y"] == 0].copy()
print("df_test_normal:", df_test_normal.shape)

# (A) Sıfıra yakın varyanslı featureları çıkar
feats, dropped_var = drop_zero_variance_features(df_train, feats, var_thresh=1e-6)
print(f"[Zero-Var] dropped {len(dropped_var)} | kept {len(feats)}")

# (B) Yüksek korelasyonlu featureları çıkar
feats, dropped_corr = drop_high_corr_features(df_train, feats, corr_thresh=0.95)
print(f"[High-Corr] dropped {len(dropped_corr)} | kept {len(feats)}")

# (C) KS-shift
feats, dropped_ks, ks_stats = drop_ks_shift_features(
    df_train, df_test_normal, feats,
    ks_thresh=0.25, max_samples=20000, seed=42
)
print(f"[KS-Shift] dropped {len(dropped_ks)} | kept {len(feats)}")

filtered_feats = feats
print("Final feature count:", len(filtered_feats))

# apply final features
df_train = df_train[filtered_feats + ["y"]].copy()
df_val   = df_val[filtered_feats + ["y"]].copy()
df_test  = df_test[filtered_feats + ["y"]].copy()

# ===========================================
# 5) StandardScaler (sadece train ile fit)
# ===========================================
scaler = StandardScaler()
X_train = scaler.fit_transform(df_train[filtered_feats].values)
X_val   = scaler.transform(df_val[filtered_feats].values)
X_test  = scaler.transform(df_test[filtered_feats].values)

y_train = df_train["y"].values.astype(np.int32)   # all 0
y_val   = df_val["y"].values.astype(np.int32)     # all 0
y_test  = df_test["y"].values.astype(np.int32)    # mix

print("Scaled shapes:", X_train.shape, X_val.shape, X_test.shape)

# ==================
# 6) Sliding window 
# ==================
def create_sliding_windows(X, y, window_size=100, stride=1, label_mode="last"):
    N, F = X.shape
    Xw, yw = [], []
    for start in range(0, N - window_size + 1, stride):
        end = start + window_size
        chunk_y = y[start:end]
        if label_mode == "any":
            label = 1 if np.any(chunk_y == 1) else 0
        elif label_mode == "last":
            label = int(chunk_y[-1])
        else:
            raise ValueError("label_mode must be 'any' or 'last'")
        Xw.append(X[start:end])
        yw.append(label)
    return np.asarray(Xw, np.float32), np.asarray(yw, np.int32)

WINDOW_SIZE = 100
STRIDE = 1
LABEL_MODE = "last"

X_train_win, y_train_win = create_sliding_windows(X_train, y_train, WINDOW_SIZE, STRIDE, LABEL_MODE)
X_val_win,   y_val_win   = create_sliding_windows(X_val,   y_val,   WINDOW_SIZE, STRIDE, LABEL_MODE)
X_test_win,  y_test_win  = create_sliding_windows(X_test,  y_test,  WINDOW_SIZE, STRIDE, LABEL_MODE)

assert y_train_win.max() == 0 and y_val_win.max() == 0, "Train/Val windows içinde attack var!"
print("Windows:", X_train_win.shape, X_val_win.shape, X_test_win.shape)
print("Test attack windows:", int((y_test_win==1).sum()), "/", len(y_test_win))

# ========================
# 7) VAE-LSTM (VAELSTMv2)
# ========================
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, TensorDataset

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
num_features = X_train_win.shape[2]
print("device:", device, "| num_features:", num_features)

X_train_t = torch.from_numpy(X_train_win).float().to(device)
X_val_t   = torch.from_numpy(X_val_win).float().to(device)
X_test_t  = torch.from_numpy(X_test_win).float().to(device)

y_test_np = y_test_win.astype(np.int32)

class VAELSTMv2(nn.Module):
    def __init__(self, input_dim, hidden_dim=128, latent_dim=64, num_layers=2, dropout=0.1):
        super().__init__()
        self.enc = nn.LSTM(
            input_dim, hidden_dim,
            num_layers=num_layers, batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0
        )
        self.fc_mu = nn.Linear(hidden_dim, latent_dim)
        self.fc_lv = nn.Linear(hidden_dim, latent_dim)
        self.dec = nn.LSTM(
            latent_dim, hidden_dim,
            num_layers=num_layers, batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0
        )
        self.fc_out = nn.Linear(hidden_dim, input_dim)

    def encode(self, x):
        _, (h, _) = self.enc(x)
        h_last = h[-1]
        return self.fc_mu(h_last), self.fc_lv(h_last)

    def reparam(self, mu, lv):
        std = torch.exp(0.5 * lv)
        eps = torch.randn_like(std)
        return mu + eps * std

    def decode(self, z, T):
        zseq = z.unsqueeze(1).repeat(1, T, 1)
        out, _ = self.dec(zseq)
        return self.fc_out(out)

    def forward(self, x):
        T = x.size(1)
        mu, lv = self.encode(x)
        z = self.reparam(mu, lv)
        recon = self.decode(z, T)
        return recon, mu, lv

# VAE loss = reconstruction (MSE) + beta * KL
def vae_loss(recon, x, mu, lv, beta=0.2):
    rec = F.mse_loss(recon, x, reduction="mean")
    kl  = -0.5 * torch.mean(1 + lv - mu.pow(2) - lv.exp())
    return rec + beta * kl, rec, kl

# Eğitim hiperparametreleri
hidden_dim = 128
latent_dim = 64
num_layers = 2
dropout    = 0.1
beta       = 0.2
lr         = 5e-4

model = VAELSTMv2(num_features, hidden_dim, latent_dim, num_layers=num_layers, dropout=dropout).to(device)
opt = torch.optim.Adam(model.parameters(), lr=lr)

BATCH_SIZE = 256
EPOCHS = 40
patience = 6

train_loader = DataLoader(TensorDataset(X_train_t), batch_size=BATCH_SIZE, shuffle=True, drop_last=False)
val_loader   = DataLoader(TensorDataset(X_val_t),   batch_size=BATCH_SIZE, shuffle=False, drop_last=False)

best_val = float("inf")
best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
pat = 0

# Early stopping ile validation loss iyileşmeyi durdurunca eğitim kesilir.
for ep in range(1, EPOCHS + 1):
    model.train()
    tr_losses = []
    for (xb,) in train_loader:
        opt.zero_grad()
        recon, mu, lv = model(xb)
        loss, _, _ = vae_loss(recon, xb, mu, lv, beta=beta)
        loss.backward()
        opt.step()
        tr_losses.append(loss.item())

    model.eval()
    va_losses = []
    with torch.no_grad():
        for (xb,) in val_loader:
            recon, mu, lv = model(xb)
            loss, _, _ = vae_loss(recon, xb, mu, lv, beta=beta)
            va_losses.append(loss.item())

    tr = float(np.mean(tr_losses))
    va = float(np.mean(va_losses))
    print(f"Epoch {ep:02d} | train_loss={tr:.6f} | val_loss={va:.6f}")

    if va < best_val - 1e-6:
        best_val = va
        pat = 0
        best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    else:
        pat += 1
        if pat >= patience:
            print("Early stopping.")
            break

model.load_state_dict(best_state)
model.eval()
print("Training done.")

# ============================================================
# 8) Reconstruction error, threshold seçimi ve değerlendirme
# ============================================================
def recon_errors(model, X_t, batch_size=256):
    loader = DataLoader(TensorDataset(X_t), batch_size=batch_size, shuffle=False, drop_last=False)
    errs = []
    with torch.no_grad():
        for (xb,) in loader:
            recon, _, _ = model(xb)
            e = torch.mean((recon - xb) ** 2, dim=(1,2))
            errs.append(e.detach().cpu().numpy())
    return np.concatenate(errs, axis=0)

err_train = recon_errors(model, X_train_t, batch_size=BATCH_SIZE)
err_val   = recon_errors(model, X_val_t,   batch_size=BATCH_SIZE)
err_test  = recon_errors(model, X_test_t,  batch_size=BATCH_SIZE)

print("err_train:", float(err_train.min()), float(err_train.mean()), float(err_train.max()))
print("err_val  :", float(err_val.min()),   float(err_val.mean()),   float(err_val.max()))
print("err_test :", float(err_test.min()),  float(err_test.mean()),  float(err_test.max()))

# Threshold: Normal validation reconstruction error yüzdelik değeri
THR_PERCENTILE = 99.7
thr = float(np.percentile(err_val, THR_PERCENTILE))
print(f"Threshold = val {THR_PERCENTILE} percentile -> {thr}")

y_pred_raw = (err_test >= thr).astype(np.int32)

# Ardışık alarm koşulu (k ve üzeri 1 gelirse alarm üret)
def persistence_smoothing(y_pred, k=5):
    y_pred = np.asarray(y_pred, dtype=np.int32)
    y_smoothed = np.zeros_like(y_pred)
    run = 0
    start = 0
    for i, v in enumerate(y_pred):
        if v == 1:
            if run == 0:
                start = i
            run += 1
        else:
            if run >= k:
                y_smoothed[start:i] = 1
            run = 0
    if run >= k:
        y_smoothed[start:len(y_pred)] = 1
    return y_smoothed

K = 5
y_pred_smooth = persistence_smoothing(y_pred_raw, k=K)

print("\n=== RAW ===")
print("Confusion matrix:\n", confusion_matrix(y_test_np, y_pred_raw))
print(classification_report(y_test_np, y_pred_raw, digits=3))

print(f"\n=== SMOOTHED (K={K}) ===")
print("Confusion matrix:\n", confusion_matrix(y_test_np, y_pred_smooth))
print(classification_report(y_test_np, y_pred_smooth, digits=3))

print("Raw alarm windows   :", int(y_pred_raw.sum()))
print("Smooth alarm windows:", int(y_pred_smooth.sum()))

print("ROC-AUC:", roc_auc_score(y_test_np, err_test))
print("PR-AUC :", average_precision_score(y_test_np, err_test))

# KS değerleri: En yüksek shift gösteren ilk 10 feature
if "ks_stats" in globals() and isinstance(ks_stats, dict) and len(ks_stats) > 0:
    top_ks = sorted([(k,v) for k,v in ks_stats.items() if np.isfinite(v)], key=lambda x: x[1], reverse=True)[:10]
    print("\nTop-10 KS stats (yüksek = daha çok shift):")
    for k,v in top_ks:
        print(f"{k:20s}  ks={v:.3f}")