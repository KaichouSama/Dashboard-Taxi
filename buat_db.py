import time
import duckdb

start_time = time.time()
print("Memulai proses membaca CSV, cleaning, mapping label, dan agregasi...")

con = duckdb.connect("nyc_taxi.duckdb")
con.execute("SET memory_limit='4GB';")

# ==============================================================================
# 1. VIEW DATA BERSIH & TERJEMAHAN KODE (ENRICHMENT)
# ==============================================================================
con.execute("""
CREATE OR REPLACE TEMP VIEW data_bersih AS
SELECT DISTINCT
    tpep_pickup_datetime,
    tpep_dropoff_datetime,
    EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) / 60.0 AS durasi_menit,
    passenger_count,
    trip_distance,
    PULocationID,
    DOLocationID,
    
    CASE VendorID
        WHEN 1 THEN 'Creative Mobile Technologies'
        WHEN 2 THEN 'VeriFone Inc.'
        ELSE 'Other'
    END AS vendor_name,
    
    CASE RatecodeID
        WHEN 1 THEN 'Standard rate'
        WHEN 2 THEN 'JFK'
        WHEN 3 THEN 'Newark'
        WHEN 4 THEN 'Nassau or Westchester'
        WHEN 5 THEN 'Negotiated fare'
        WHEN 6 THEN 'Group ride'
        ELSE 'Unknown'
    END AS jenis_tarif,
    
    CASE payment_type
        WHEN 1 THEN 'Credit card'
        WHEN 2 THEN 'Cash'
        WHEN 3 THEN 'No charge'
        WHEN 4 THEN 'Dispute'
        WHEN 5 THEN 'Unknown'
        WHEN 6 THEN 'Voided trip'
        ELSE 'Other'
    END AS metode_bayar,
    
    fare_amount,
    COALESCE(tip_amount, 0) AS tip_amount,
    COALESCE(tolls_amount, 0) AS tolls_amount,
    total_amount
FROM read_csv_auto('data_csv/*.csv', union_by_name=true, ignore_errors=true)
WHERE 
    -- 1. Penanganan Missing Value
    tpep_pickup_datetime IS NOT NULL
    AND tpep_dropoff_datetime IS NOT NULL
    AND payment_type IS NOT NULL
    AND RatecodeID IS NOT NULL
    AND VendorID IS NOT NULL

    -- 2. Filter Anomali Waktu & Durasi (1 menit s/d 3 jam)
    AND tpep_pickup_datetime >= '2019-01-01 00:00:00' 
    AND tpep_pickup_datetime < '2020-07-01 00:00:00'
    AND EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) BETWEEN 60 AND 10800

    -- 3. Filter Outlier Jarak, Tarif, Tip, & Tol
    AND fare_amount BETWEEN 2.5 AND 500
    AND total_amount BETWEEN 2.5 AND 600
    AND trip_distance BETWEEN 0.1 AND 100
    AND COALESCE(tip_amount, 0) BETWEEN 0 AND 200
    AND COALESCE(tolls_amount, 0) BETWEEN 0 AND 100

    -- 4. Filter Anomali Kecepatan (0.5 - 80 mph)
    AND (trip_distance / (EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) / 3600.0)) BETWEEN 0.5 AND 80

    -- 5. Filter Validitas Kategori & Zona NYC
    AND passenger_count BETWEEN 1 AND 6
    AND RatecodeID BETWEEN 1 AND 6
    AND payment_type BETWEEN 1 AND 6
    AND PULocationID BETWEEN 1 AND 263
    AND DOLocationID BETWEEN 1 AND 263;
""")

# ==============================================================================
# 2. TABEL REKAP WAKTU (Nama Hari Bahasa Indonesia, Istilah Lain Inggris)
# ==============================================================================
print("Membuat tabel rekap_waktu...")
con.execute("""
    CREATE OR REPLACE TABLE rekap_waktu AS
    SELECT 
        CAST(tpep_pickup_datetime AS DATE) AS tanggal,
        CASE EXTRACT(ISODOW FROM tpep_pickup_datetime)
            WHEN 1 THEN 'Senin'
            WHEN 2 THEN 'Selasa'
            WHEN 3 THEN 'Rabu'
            WHEN 4 THEN 'Kamis'
            WHEN 5 THEN 'Jumat'
            WHEN 6 THEN 'Sabtu'
            WHEN 7 THEN 'Minggu'
        END AS nama_hari,
        EXTRACT(ISODOW FROM tpep_pickup_datetime) AS urutan_hari,
        EXTRACT(HOUR FROM tpep_pickup_datetime) AS jam,
        metode_bayar,
        jenis_tarif,
        vendor_name,
        COUNT(*) AS total_trip,
        ROUND(AVG(fare_amount), 2) AS avg_tarif,
        ROUND(AVG(tip_amount), 2) AS avg_tip,
        ROUND(AVG(trip_distance), 2) AS avg_jarak,
        ROUND(AVG(durasi_menit), 2) AS avg_durasi,
        ROUND(SUM(total_amount), 2) AS total_pendapatan
    FROM data_bersih
    GROUP BY 1, 2, 3, 4, 5, 6, 7
    ORDER BY 1, 4;
""")

# ==============================================================================
# 3. TABEL REKAP LOKASI PENJEMPUTAN (PICKUP / ASAL)
# ==============================================================================
print("Membuat tabel rekap_lokasi_asal...")
con.execute("""
    CREATE OR REPLACE TABLE rekap_lokasi_asal AS
    SELECT 
        d.PULocationID AS location_id,
        COALESCE(z.Borough, 'Unknown') AS borough,
        COALESCE(z.Zone, 'Zone ' || CAST(d.PULocationID AS VARCHAR)) AS nama_zona,
        COALESCE(z.service_zone, 'Unknown') AS service_zone,
        COUNT(*) AS total_trip,
        ROUND(AVG(d.fare_amount), 2) AS avg_tarif,
        ROUND(AVG(d.tip_amount), 2) AS avg_tip,
        ROUND(AVG(d.trip_distance), 2) AS avg_jarak,
        ROUND(AVG(d.durasi_menit), 2) AS avg_durasi
    FROM data_bersih d
    LEFT JOIN read_csv_auto('taxi_zone_lookup.csv') z
        ON d.PULocationID = z.LocationID
    GROUP BY 1, 2, 3, 4
    ORDER BY 5 DESC;
""")

# ==============================================================================
# 4. TABEL REKAP LOKASI TUJUAN (DROPOFF / TUJUAN)
# ==============================================================================
print("Membuat tabel rekap_lokasi_tujuan...")
con.execute("""
    CREATE OR REPLACE TABLE rekap_lokasi_tujuan AS
    SELECT 
        d.DOLocationID AS location_id,
        COALESCE(z.Borough, 'Unknown') AS borough,
        COALESCE(z.Zone, 'Zone ' || CAST(d.DOLocationID AS VARCHAR)) AS nama_zona,
        COALESCE(z.service_zone, 'Unknown') AS service_zone,
        COUNT(*) AS total_trip,
        ROUND(AVG(d.fare_amount), 2) AS avg_tarif,
        ROUND(AVG(d.tip_amount), 2) AS avg_tip,
        ROUND(AVG(d.trip_distance), 2) AS avg_jarak,
        ROUND(AVG(d.durasi_menit), 2) AS avg_durasi
    FROM data_bersih d
    LEFT JOIN read_csv_auto('taxi_zone_lookup.csv') z
        ON d.DOLocationID = z.LocationID
    GROUP BY 1, 2, 3, 4
    ORDER BY 5 DESC;
""")

# ==============================================================================
# 5. TABEL REKAP RUTE TERPOPULER (ASAL -> TUJUAN)
# ==============================================================================
print("Membuat tabel rekap_rute...")
con.execute("""
    CREATE OR REPLACE TABLE rekap_rute AS
    SELECT 
        COALESCE(pu.Borough || ' - ' || pu.Zone, 'Zone ' || CAST(d.PULocationID AS VARCHAR)) AS asal,
        COALESCE(do_z.Borough || ' - ' || do_z.Zone, 'Zone ' || CAST(d.DOLocationID AS VARCHAR)) AS tujuan,
        COUNT(*) AS total_trip,
        ROUND(AVG(d.fare_amount), 2) AS avg_tarif,
        ROUND(AVG(d.durasi_menit), 2) AS avg_durasi
    FROM data_bersih d
    LEFT JOIN read_csv_auto('taxi_zone_lookup.csv') pu ON d.PULocationID = pu.LocationID
    LEFT JOIN read_csv_auto('taxi_zone_lookup.csv') do_z ON d.DOLocationID = do_z.LocationID
    GROUP BY 1, 2
    ORDER BY 3 DESC
    LIMIT 50;
""")

con.close()
durasi = round(time.time() - start_time, 2)
print(
    f"Selesai dalam {durasi} detik! Database 'nyc_taxi.duckdb' siap digunakan."
)