from __future__ import annotations
from datetime import datetime, timedelta
from typing import Dict, Iterator, Tuple, Optional
import pandas as pd
from .config import (
    CSV_PATH,
    LABEL_COL,
    TIMESTAMP_COL,
    USE_SYNTHETIC_TIME,
    START_DATETIME,
    STEP_SECONDS,
    START_ROW,
    END_ROW,
)


# =====================
# CSV yükleme ve cache
# =====================
_df_cache: Optional[pd.DataFrame] = None


def load_dataframe() -> pd.DataFrame:
    """
    CSV dosyasını yükler ve sonuç DataFrame'i önbellekte tutar.
    START_ROW ve END_ROW ayarları burada uygulanır. 
    Böylece replay sadece istenen veri aralığı üzerinde çalışır.
    """
    global _df_cache
    if _df_cache is not None:
        return _df_cache

    if not CSV_PATH.exists():
        raise FileNotFoundError(f"CSV dosyası bulunamadı: {CSV_PATH}")

    print(f"[Replay] Loading CSV: {CSV_PATH}")
    df = pd.read_csv(CSV_PATH)

    # START_ROW ve END_ROW aralığını uygula.
    start = START_ROW or 0
    end = END_ROW

    df = df.iloc[start:end].reset_index(drop=True)

    _df_cache = df
    print(f"[Replay] DataFrame shape after slicing: {df.shape}")
    return _df_cache


# ==================
# Timestamp üretimi
# ==================

def build_timestamps(df: pd.DataFrame) -> pd.Series:
    """
    DataFrame satırları için bir zaman serisi üretir.
    Gerçek timestamp kullanılacaksa TIMESTAMP_COL pandas.to_datetime ile parse edilir.
    Diğer durumda START_DATETIME'dan başlayarak STEP_SECONDS aralıklarla sentetik
    bir zaman serisi oluşturulur.
    """
    n = len(df)
    if n == 0:
        raise ValueError("[Replay] DataFrame boş.")

    # Gerçek timestamp kullanımı
    if (TIMESTAMP_COL is not None) and (not USE_SYNTHETIC_TIME):
        if TIMESTAMP_COL not in df.columns:
            raise KeyError(
                f"[Replay] TIMESTAMP_COL='{TIMESTAMP_COL}' DataFrame kolonları içinde yok."
            )

        ts = pd.to_datetime(df[TIMESTAMP_COL], errors="coerce")

        # Parse edilemeyen değerler varsa veri geçersiz kabul edilir.
        if ts.isna().any():
            raise ValueError(
                "[Replay] Timestamp parse edilirken NaN değerler oluştu. "
                "TIMESTAMP_COL formatını kontrol et ya da USE_SYNTHETIC_TIME=True yap."
            )

        print(f"[Replay] Using real timestamps from column '{TIMESTAMP_COL}'")
        return ts

    # Sentetik zaman üretimi
    print(
        f"[Replay] Using synthetic timestamps from {START_DATETIME.isoformat()} "
        f"step={STEP_SECONDS}s"
    )

    start_dt: datetime = START_DATETIME
    delta = timedelta(seconds=STEP_SECONDS)
    times = [start_dt + i * delta for i in range(n)]
    return pd.Series(times)


# ==========================================
# Replay iterator
# ==========================================

def iter_replay_rows() -> Iterator[Tuple[int, Dict, datetime]]:
    """Replay akışında kullanılacak ana iterator."""
    df = load_dataframe()
    ts_series = build_timestamps(df)

    for i, (_, row) in enumerate(df.iterrows()):
        row_dict = row.to_dict()
        ts: datetime = ts_series.iloc[i].to_pydatetime()  # type: ignore

        yield i, row_dict, ts
