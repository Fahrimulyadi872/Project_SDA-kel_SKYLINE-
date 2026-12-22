# SafeChat Room 🛡️

**Sistem Informasi Forum Diskusi Berbasis Web dengan Auto-Filter Konten Toxic**
menggunakan String Matching berbasis Hash Table + **Leet-Speak Detection** — dibangun dengan Python Flask.

---

## Cara Menjalankan

```bash
# 1. Masuk ke folder proyek
cd safechat

# 2. Install dependensi
pip install -r requirements.txt

# 3. Jalankan server
python app.py

# 4. Buka browser
# http://127.0.0.1:5000
```

---

## Struktur Proyek

```
safechat/
├── app.py                  ← Backend Flask + ToxicFilterHashTable + LeetSpeakEngine
├── requirements.txt
├── templates/
│   └── index.html          ← Single-page HTML (Join + Chat + Info Panel)
└── static/
    ├── css/style.css       ← Stylesheet (dark theme, responsive)
    └── js/app.js           ← Frontend JS (polling, render, leet badge, filter feedback)
```

---

## Arsitektur Struktur Data

### Hash Table + Leet-Speak Detection Engine

```python
class ToxicFilterHashTable:
    def __init__(self):
        self._hash_table: set = set()    # O(1) lookup
        self._leet_patterns: list = []   # regex untuk variasi hybrid leet
```

### Tabel Konversi Leet-Speak

| Karakter Leet | Huruf Asli | Contoh         |
|---------------|------------|----------------|
| `4` / `@`     | `a`        | `4njing` → `anjing` |
| `3`           | `e`        | `br3ngs3k` → `brengsek` |
| `1` / `!`     | `i`        | `b4b1` → `babi` |
| `0`           | `o`        | `g0bl0k` → `goblok` |
| `5` / `$`     | `s`        | `$etan` → `setan` |
| `7`           | `t`        | `7olol` → `tolol` |
| `6` / `9`     | `g`        | `an6ing` → `anjing` |

### Tiga Lapis Pengecekan

```
Input token: "4nj1ng"
                │
     ┌──────────▼──────────┐
     │  Lapis 1: Hash O(1) │  "4nj1ng" in hash_table? → No
     └──────────┬──────────┘
                │
     ┌──────────▼────────────────┐
     │  Lapis 2: Normalisasi     │  normalize("4nj1ng") → "anjing"
     │          + Hash O(1)      │  "anjing" in hash_table? → YES ✓ → SENSOR
     └───────────────────────────┘
```

```
Input token: "4Nj!Ng" (hybrid mixed-case)
                │
     ┌──────────▼──────────┐
     │  Lapis 1: Hash O(1) │  → No
     └──────────┬──────────┘
                │
     ┌──────────▼──────────┐
     │  Lapis 2: Normalize │  → "anjing" → YES ✓ → SENSOR
     └─────────────────────┘
```

```
Input token: "anj1ng" (huruf + angka campuran)
                │
     ┌──────────▼──────────┐
     │  Lapis 1: Hash O(1) │  → No
     └──────────┬──────────┘
                │
     ┌──────────▼──────────┐
     │  Lapis 2: Normalize │  → "anjing" → YES ✓ → SENSOR
     └─────────────────────┘
```

### Kompleksitas

| Operasi               | Kompleksitas |
|-----------------------|-------------|
| Hash lookup           | O(1) rata-rata |
| Normalisasi leet      | O(k) — k = panjang kata |
| Regex pattern match   | O(P) — P = jumlah pattern |
| Filter 1 pesan        | O(n) — n = jumlah token |

---

## Contoh Kata yang Terdeteksi

| Input User    | Terdeteksi Sebagai | Output       |
|---------------|--------------------|--------------|
| `anjing`      | kata kasar biasa   | `******`     |
| `4njing`      | leet-speak (a→4)   | `******`     |
| `4nj1ng`      | leet-speak (a→4, i→1) | `******` |
| `b4b1`        | leet-speak (a→4, i→1) | `****`   |
| `@su`         | leet-speak (a→@)   | `***`        |
| `g0bl0k`      | leet-speak (o→0)   | `******`     |
| `1d10t`       | leet-speak (i→1, o→0) | `*****`  |
| `k0nt0l`      | leet-speak (o→0)   | `******`     |

---

## API Endpoints

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| POST | `/api/join` | Bergabung ke ruangan |
| POST | `/api/send` | Kirim pesan (auto-filter + leet detection) |
| GET | `/api/messages` | Ambil pesan (dengan polling) |
| GET | `/api/stats` | Statistik Hash Table + jumlah pola leet |
| POST | `/api/admin/add-word` | Tambah kata ke Hash Table (otomatis generate leet pattern) |
| POST | `/api/admin/remove-word` | Hapus kata dari Hash Table |
| POST | `/api/leave` | Keluar dari ruangan |
