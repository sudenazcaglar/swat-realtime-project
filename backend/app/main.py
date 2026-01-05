import asyncio
from datetime import datetime
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .model import SwatVaeLstmModel
from .replay import load_dataframe, build_timestamps
from .config import (
    FEATURE_COLS,
    LABEL_COL,
    DEFAULT_SPEED,
)


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========
# Playback
# =========
class PlaybackState:
    '''
    REST endpoint'leri üzerinden playback (play/pause, hız, yön, jump) kontrolünü
    tek bir state üzerinde tutar.
    '''
    def __init__(self):
        self.speed: float = DEFAULT_SPEED  # normal hız
        self.playing: bool = True          # play/pause
        self.direction: int = 1            # ileri/geri
        self.current_index: int = 0        # hangi satırdayız
        self.jump_requested: bool = False  # jump isteği
        self.jump_to: int = 0              # hedef index

state = PlaybackState()


# ======================
# Model ve veri yükleme
# ======================
# Model tek sefer yüklenecek
model = SwatVaeLstmModel()

# Replay verisi tek seferlik yüklenir
df = load_dataframe()
timestamps = build_timestamps(df)
N = len(df)


# ===============
# REST Endpoints
# ===============
# İstemci playback durumunu sorgular ve kontrol komutlarını gönderir

@app.get("/status")
def get_status():
    """Mevcut playback durumunu ve toplam satır sayısını döndürür."""
    return {
        "playing": state.playing,
        "speed": state.speed,
        "direction": state.direction,
        "current_index": state.current_index,
        "total_rows": N,
    }


@app.post("/control/play")
def play():
    """Replay akışını devam ettirir."""
    state.playing = True
    return {"status": "ok", "playing": True}


@app.post("/control/pause")
def pause():
    """Replay akışını duraklatır."""
    state.playing = False
    return {"status": "ok", "playing": False}


@app.post("/control/speed/{factor}")
def set_speed(factor: float):
    """
    Replay hız çarpanını ayarlar.
    factor <= 0 ise minimum değere çekilir.
    """
    if factor <= 0:
        factor = 0.1

    state.speed = factor
    return {"status": "ok", "speed": state.speed}


@app.post("/control/direction/{dir_flag}")
def set_direction(dir_flag: int):
    """Akış yönünü ayarlar. dir_flag >= 0 ileri, dir_flag < 0 geri."""
    state.direction = 1 if dir_flag >= 0 else -1
    return {"status": "ok", "direction": state.direction}


@app.post("/control/jump/{index}")
def jump_to_index(index: int):
    """Replay'i belirtilen satır indeksine alır."""
    if index < 0:
        index = 0
    elif index >= N:
        index = N - 1

    state.jump_requested = True
    state.jump_to = index
    return {"status": "ok", "jump_to": index}


# =================
# WebSocket Stream
# =================
@app.websocket("/ws/stream")
async def ws_stream(ws: WebSocket):
    await ws.accept()

    # İstemci bağlandığında başlangıç satırı sıfırlanır.
    state.current_index = 0

    try:
        while True:

            # Duraklatma aktifse kısa aralıklarla beklenir.
            while not state.playing:
                await asyncio.sleep(0.1)

            # Jump istenmişse index güncellenir ve modelin pencere buffer'ı sıfırlanır.
            if state.jump_requested:
                state.current_index = state.jump_to
                model.buffer = []
                state.jump_requested = False

            i = state.current_index

            # Yöne göre bir sonraki index hesaplanır.
            next_i = i + state.direction

            # Sınır kontrolü
            if next_i < 0:
                next_i = 0
            if next_i >= N:
                next_i = N - 1

            # Zaman damgalarına göre bekleme süresi hesaplanır.
            # Speed arttıkça bekleme azalır, speed azaldıkça bekleme artar.
            if i > 0:
                dt_real = (timestamps[next_i] - timestamps[i]).total_seconds()
                await asyncio.sleep(max(dt_real / state.speed, 0))

            # Mevcut satırı al.
            row_dict = df.iloc[i].to_dict()
            ts = timestamps[i]

            # Model penceresi güncellenir. Pencere hazır olduğunda prediction üretilir.
            model.update_window(row_dict)
            prediction = model.predict() if model.ready() else None

            # İstemciye gönderilecek mesaj
            msg = {
                "index": i,
                "timestamp": ts.isoformat(),
                "sensors": {c: float(row_dict[c]) for c in FEATURE_COLS},
                "label": row_dict[LABEL_COL] if LABEL_COL in row_dict else None,
                "prediction": prediction,
            }

            await ws.send_json(msg)

            # Sonraki satıra ilerle.
            state.current_index = next_i

    except WebSocketDisconnect:
        # İstemci bağlantıyı kapattığında döngü sonlanır.
        print("Client disconnected.")
    except Exception as e:
        print("WebSocket error:", e)
        # Starlette zaten kapatıyor bu yüzden close çağrısı kaldırıldı.
