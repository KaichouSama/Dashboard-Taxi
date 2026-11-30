import duckdb
import joblib
from lightgbm import LGBMRegressor
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

# 1. Baca data ringkas dari DuckDB ML (hemat RAM, hanya ~50 MB)
con = duckdb.connect("nyc_taxi_ml.duckdb", read_only=True)
df = con.execute("SELECT * FROM training_agregat").df()
con.close()

# Ubah fitur kategori menjadi tipe 'category' untuk LightGBM
cat_cols = ["PULocationID", "DOLocationID", "hari"]
for col in cat_cols:
  df[col] = df[col].astype("category")

train_df, test_df = train_test_split(df, test_size=0.2, random_state=42)

# ==============================================================================
# TAHAP 1: MODEL PREDIKSI JARAK (avg_jarak)
# ==============================================================================
fitur_1 = ["PULocationID", "DOLocationID", "jam", "hari"]
model_jarak = LGBMRegressor(
    n_estimators=250, learning_rate=0.08, random_state=42, n_jobs=-1
)
model_jarak.fit(
    train_df[fitur_1],
    train_df["avg_jarak"],
    sample_weight=train_df["jumlah_trip"],
)

pred_jarak = model_jarak.predict(test_df[fitur_1])
print(
    f"[1. Model Jarak]  MAE: {mean_absolute_error(test_df['avg_jarak'], pred_jarak, sample_weight=test_df['jumlah_trip']):.2f} mil"
    f" | R2: {r2_score(test_df['avg_jarak'], pred_jarak, sample_weight=test_df['jumlah_trip']):.3f}"
)

# ==============================================================================
# TAHAP 2: MODEL PREDIKSI DURASI (avg_durasi)
# ==============================================================================
fitur_2 = ["PULocationID", "DOLocationID", "jam", "hari", "avg_jarak"]
model_durasi = LGBMRegressor(
    n_estimators=250, learning_rate=0.08, random_state=42, n_jobs=-1
)
model_durasi.fit(
    train_df[fitur_2],
    train_df["avg_durasi"],
    sample_weight=train_df["jumlah_trip"],
)

# Evaluasi berantai menggunakan hasil prediksi jarak Tahap 1
test_stage2 = test_df[fitur_1].copy()
test_stage2["avg_jarak"] = pred_jarak
pred_durasi = model_durasi.predict(test_stage2)
print(
    f"[2. Model Durasi] MAE: {mean_absolute_error(test_df['avg_durasi'], pred_durasi, sample_weight=test_df['jumlah_trip']):.2f} menit"
    f" | R2: {r2_score(test_df['avg_durasi'], pred_durasi, sample_weight=test_df['jumlah_trip']):.3f}"
)

# ==============================================================================
# TAHAP 3: MODEL PREDIKSI TARIF (avg_tarif)
# ==============================================================================
fitur_3 = [
    "PULocationID",
    "DOLocationID",
    "jam",
    "hari",
    "avg_jarak",
    "avg_durasi",
]
model_tarif = LGBMRegressor(
    n_estimators=250, learning_rate=0.08, random_state=42, n_jobs=-1
)
model_tarif.fit(
    train_df[fitur_3],
    train_df["avg_tarif"],
    sample_weight=train_df["jumlah_trip"],
)

# Evaluasi berantai penuh menggunakan hasil prediksi jarak & durasi
test_stage3 = test_stage2.copy()
test_stage3["avg_durasi"] = pred_durasi
pred_tarif = model_tarif.predict(test_stage3)
print(
    f"[3. Model Tarif]  MAE: ${mean_absolute_error(test_df['avg_tarif'], pred_tarif, sample_weight=test_df['jumlah_trip']):.2f}"
    f" | R2: {r2_score(test_df['avg_tarif'], pred_tarif, sample_weight=test_df['jumlah_trip']):.3f}"
)

# Simpan ketiga model ke folder models/ atau direktori utama
joblib.dump(model_jarak, "distance_model.pkl")
joblib.dump(model_durasi, "duration_model.pkl")
joblib.dump(model_tarif, "fare_model.pkl")
print(
    "\nKetiga model (.pkl) berhasil disimpan dan siap diintegrasikan ke"
    " Streamlit!"
)