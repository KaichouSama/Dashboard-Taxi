import time
import duckdb

start_time = time.time()
print(
    "Memulai proses pembuatan database training ML (100% data teragregasi)..."
)

con = duckdb.connect("nyc_taxi_ml.duckdb")
con.execute("SET memory_limit='4GB';")

# ==============================================================================
# 1. BUAT TABEL TRAINING AGREGAT BERBOBOT DARI 100% DATA BERSIH
# ==============================================================================
# Mengelompokkan seluruh perjalanan reguler (RatecodeID = 1) berdasarkan:
# (PULocationID, DOLocationID, jam, hari) beserta bobot jumlah perjalanannya.
con.execute("""
    CREATE OR REPLACE TABLE training_agregat AS
    SELECT 
        CAST(PULocationID AS SMALLINT) AS PULocationID,
        CAST(DOLocationID AS SMALLINT) AS DOLocationID,
        CAST(EXTRACT(HOUR FROM tpep_pickup_datetime) AS TINYINT) AS jam,
        CAST(EXTRACT(ISODOW FROM tpep_pickup_datetime) AS TINYINT) AS hari,
        COUNT(*) AS jumlah_trip,
        CAST(ROUND(AVG(trip_distance), 3) AS FLOAT) AS avg_jarak,
        CAST(ROUND(AVG(EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) / 60.0), 3) AS FLOAT) AS avg_durasi,
        CAST(ROUND(AVG(fare_amount), 3) AS FLOAT) AS avg_tarif
    FROM read_csv_auto('data_csv/*.csv', union_by_name=true, ignore_errors=true)
    WHERE 
        -- 1. Penanganan Missing Value
        tpep_pickup_datetime IS NOT NULL
        AND tpep_dropoff_datetime IS NOT NULL
        AND PULocationID BETWEEN 1 AND 263
        AND DOLocationID BETWEEN 1 AND 263

        -- 2. Filter Periode & Durasi (1 menit s/d 3 jam)
        AND tpep_pickup_datetime >= '2019-01-01 00:00:00' 
        AND tpep_pickup_datetime < '2020-07-01 00:00:00'
        AND EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) BETWEEN 60 AND 10800

        -- 3. Fokus pada argo reguler (Standard rate) agar pola jarak-durasi-tarif konsisten
        AND RatecodeID = 1

        -- 4. Filter Outlier Jarak, Tarif, & Kecepatan (1 - 75 mph)
        AND fare_amount BETWEEN 2.5 AND 300
        AND trip_distance BETWEEN 0.1 AND 80
        AND (trip_distance / (EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) / 3600.0)) BETWEEN 1 AND 75
    GROUP BY 1, 2, 3, 4;
""")

# Cek statistik hasil ringkasan
stats = con.execute("""
    SELECT 
        COUNT(*) AS total_kombinasi_unik,
        SUM(jumlah_trip) AS total_trip_terwakili
    FROM training_agregat
""").fetchone()

con.close()
durasi = round(time.time() - start_time, 2)
print(f"Selesai dalam {durasi} detik!")
print(f"- Total transaksi mentah yang diproses : {stats[1]:,} perjalanan")
print(f"- Menyusut menjadi baris training      : {stats[0]:,} kombinasi unik")
print("Database 'nyc_taxi_ml.duckdb' siap digunakan untuk melatih model!")