# SWaT – Gerçek Zamanlı Anomali Tespiti ve İzleme Sistemi

SWaT (Secure Water Treatment) veri seti üzerinde geliştirilen, endüstriyel kontrol sistemlerinde (ICS) gerçek zamanlı siber saldırı tespiti yapan VAE-LSTM tabanlı denetimsiz anomali tespit sistemi. Proje; zaman serisi veri ön işleme, VAE-LSTM tabanlı anomali tespiti, sensör bazlı sapma analizi ve gerçek zamanlı izleme arayüzünü uçtan uca bir mimaride bir araya getirir.

**Proje Detayları & Dokümantasyon: https://swat-portfolio.vercel.app/**

<img width="1420" height="826" alt="1-gercek-zamanli-akis-paneli" src="https://github.com/user-attachments/assets/d82a7d95-33eb-447d-b70c-de9213c759ac" />

## Özellikler

- VAE-LSTM hibrit derin öğrenme modeli
- Denetimsiz eğitim yaklaşımı
- Sliding Window tabanlı zaman serisi analizi
- Reconstruction Error ile anomali skorlama
- Threshold + Persistence filtreleme
- Gerçek zamanlı WebSocket veri akışı
- Sensör bazlı Heatmap ve Z-Score analizi
- Replay sistemi ile geçmiş verilerin canlı simülasyonu

## Teknolojiler

- Python
- PyTorch
- FastAPI
- WebSocket
- React
- TypeScript
- Tailwind CSS
- Pandas
- NumPy
- Scikit-learn

## Sistem Mimarisi

<img width="2036" height="781" alt="sistem-mimari-diyagrami" src="https://github.com/user-attachments/assets/b404e3f1-31dd-4ff0-8021-bb4fa50d0b7f" />

## Performans

| Metric | Score |
|--------|------:|
| Precision | **0.92** |
| Recall | **0.68** |
| F1-Score | **0.78** |
| ROC-AUC | **0.91** |
| PR-AUC | **0.78** |
| Cohen's Kappa | **0.76** |

## Amaç

Endüstriyel su arıtma tesislerinden elde edilen sensör verilerini analiz ederek, daha önce görülmemiş siber saldırıları düşük yanlış pozitif oranıyla gerçek zamanlı olarak tespit edebilen açıklanabilir bir anomali tespit sistemi geliştirmek.

<img width="1420" height="826" alt="1-gercek-zamanli-akis-paneli" src="https://github.com/user-attachments/assets/d82a7d95-33eb-447d-b70c-de9213c759ac" />

<img width="1420" height="826" alt="2-sensor-isi-haritasi" src="https://github.com/user-attachments/assets/1b23709e-535b-4dec-9343-74005053c4fe" />

<img width="1420" height="826" alt="4-replay-mekanizmasi" src="https://github.com/user-attachments/assets/e27aac51-675d-40ce-ac35-8779ddb24728" />

<img width="1420" height="826" alt="3-olay-kayit-paneli" src="https://github.com/user-attachments/assets/83c8d367-2f45-47aa-b927-e6f3cf46a7f3" />
