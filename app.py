import pandas as pd
import streamlit as st
from utils import format_pendapatan_ringkas, load_all_data
from views import tab_jam_sibuk, tab_lokasi, tab_prediksi, tab_tren

# ==============================================================================
# 1. KONFIGURASI HALAMAN & CUSTOM CSS
# ==============================================================================
st.set_page_config(
    page_title="Dashboard Analisis Taksi NYC",
    page_icon="🚖",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    /* Tata letak kontainer utama lebih proporsional */
    .block-container {
        padding-top: 1.6rem;
        padding-bottom: 2rem;
    }

    /* Styling Kartu KPI Utama (4 kartu di atas) */
    div[data-testid="metric-container"] {
        background: linear-gradient(145deg, #1E2433 0%, #141822 100%);
        border: 1px solid rgba(247, 183, 49, 0.28);
        border-left: 5px solid #F7B731;
        padding: 14px 16px;
        border-radius: 12px;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.15);
    }
    div[data-testid="metric-container"] label {
        color: #CBD5E0 !important;
        font-size: 0.85rem !important;
        font-weight: 600 !important;
    }
    div[data-testid="metric-container"] div[data-testid="stMetricValue"] {
        color: #FFFFFF !important;
        font-size: 1.45rem !important;
        font-weight: 700 !important;
        white-space: nowrap !important;
        overflow: visible !important;
    }
    div[data-testid="metric-container"] div[data-testid="stMetricDelta"] {
        flex-wrap: wrap !important;
        white-space: normal !important;
        overflow: visible !important;
    }
    div[data-testid="metric-container"] div[data-testid="stMetricDelta"] > div {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
        font-size: 0.78rem !important;
        line-height: 1.3;
    }

    /* Styling khusus kartu border bawaan st.metric(border=True) di dalam Tab (misal Tab 4) */
    [data-testid="stMetric"][data-border="true"] {
        background-color: rgba(247, 183, 49, 0.04);
        border: 1px solid rgba(128, 128, 128, 0.22);
        border-top: 3px solid #F7B731;
        border-radius: 10px;
        padding: 12px 14px;
    }
    [data-testid="stMetric"][data-border="true"] [data-testid="stMetricValue"] {
        font-size: 1.38rem !important;
        font-weight: 700 !important;
    }

    /* Mempertegas tampilan tab navigasi */
    button[data-baseweb="tab"] {
        font-size: 0.95rem !important;
        font-weight: 600 !important;
        padding-top: 0.55rem !important;
        padding-bottom: 0.55rem !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# 2. LOAD DATA & BENCHMARK KESELURUHAN
# ==============================================================================
df_waktu, df_asal, df_tujuan, df_rute = load_all_data()

benchmark_harian_trip = df_waktu.groupby("tanggal")["total_trip"].sum().mean()
benchmark_tarif = df_waktu["avg_tarif"].mean()
benchmark_durasi = df_waktu["avg_durasi"].mean()

# ==============================================================================
# 3. SIDEBAR FILTER
# ==============================================================================
with st.sidebar:
  st.header("🎛️ Filter Analisis")
  st.caption("Filter berlaku untuk KPI utama serta Tab 1 & Tab 2.")

  min_date = df_waktu["tanggal"].min().date()
  max_date = df_waktu["tanggal"].max().date()

  preset_periode = st.selectbox(
      "⚡ Preset Cepat Periode",
      [
          "Semua Periode (2019–2020)",
          "Pra-Pandemi (Full Tahun 2019)",
          "Awal Pandemi (Mar–Jun 2020)",
          "Pilih Rentang Manual",
      ],
  )

  if preset_periode == "Semua Periode (2019–2020)":
    default_range = (min_date, max_date)
  elif preset_periode == "Pra-Pandemi (Full Tahun 2019)":
    default_range = (
        pd.to_datetime("2019-01-01").date(),
        pd.to_datetime("2019-12-31").date(),
    )
  elif preset_periode == "Awal Pandemi (Mar–Jun 2020)":
    default_range = (pd.to_datetime("2020-03-01").date(), max_date)
  else:
    default_range = (
        pd.to_datetime("2019-01-01").date(),
        pd.to_datetime("2019-01-07").date(),
    )

  rentang_tanggal = st.date_input(
      "📅 Rentang Tanggal",
      value=default_range,
      min_value=min_date,
      max_value=max_date,
  )

  urutan_hari = [
      "Senin",
      "Selasa",
      "Rabu",
      "Kamis",
      "Jumat",
      "Sabtu",
      "Minggu",
  ]
  pilihan_hari = st.multiselect(
      "📆 Pilih Hari", options=urutan_hari, default=urutan_hari
  )

  rentang_jam = st.slider(
      "⏰ Rentang Jam",
      min_value=0,
      max_value=23,
      value=(0, 23),
      format="%02d:00",
  )

  st.divider()
  pilihan_bayar = st.multiselect(
      "💳 Metode Pembayaran",
      options=df_waktu["metode_bayar"].unique(),
      default=df_waktu["metode_bayar"].unique(),
  )

  pilihan_tarif = st.multiselect(
      "🏷️ Jenis Tarif (Ratecode)",
      options=df_waktu["jenis_tarif"].unique(),
      default=df_waktu["jenis_tarif"].unique(),
  )

# ==============================================================================
# 4. PENERAPAN FILTER
# ==============================================================================
df_filtered = df_waktu[
    (df_waktu["nama_hari"].isin(pilihan_hari))
    & (df_waktu["jam"].between(rentang_jam[0], rentang_jam[1]))
    & (df_waktu["metode_bayar"].isin(pilihan_bayar))
    & (df_waktu["jenis_tarif"].isin(pilihan_tarif))
]

if len(rentang_tanggal) == 2:
  start_dt, end_dt = pd.to_datetime(rentang_tanggal[0]), pd.to_datetime(
      rentang_tanggal[1]
  )
  df_filtered = df_filtered[
      (df_filtered["tanggal"] >= start_dt) & (df_filtered["tanggal"] <= end_dt)
  ]
elif len(rentang_tanggal) == 1:
  start_dt = end_dt = pd.to_datetime(rentang_tanggal[0])
  df_filtered = df_filtered[df_filtered["tanggal"] == start_dt]
else:
  start_dt, end_dt = pd.to_datetime(min_date), pd.to_datetime(max_date)

if df_filtered.empty:
  st.warning(
      "⚠️ Tidak ada data yang sesuai dengan kombinasi filter saat ini. Silakan"
      " sesuaikan pilihan di sidebar."
  )
  st.stop()

jumlah_tgl_unik = df_filtered["tanggal"].nunique()

# ==============================================================================
# 5. HEADER & KPI CARDS
# ==============================================================================
st.title("🚖 Dashboard Analisis & Prediksi NYC Yellow Taxi")
label_periode = (
    start_dt.strftime("%d %b %Y")
    if jumlah_tgl_unik == 1
    else f"{start_dt.strftime('%d %b %Y')} – {end_dt.strftime('%d %b %Y')}"
)
st.caption(
    f"Periode Aktif: **{label_periode}** ({jumlah_tgl_unik} hari)  •  Rentang"
    f" Jam: **{rentang_jam[0]:02d}:00 – {rentang_jam[1]:02d}:59**"
)

total_trip = df_filtered["total_trip"].sum()
total_rev = df_filtered["total_pendapatan"].sum()
avg_tarif = df_filtered["avg_tarif"].mean()
avg_durasi = df_filtered["avg_durasi"].mean()

avg_trip_per_hari = df_filtered.groupby("tanggal")["total_trip"].sum().mean()
delta_harian = (
    (avg_trip_per_hari - benchmark_harian_trip) / benchmark_harian_trip
) * 100
delta_tarif = avg_tarif - benchmark_tarif
delta_durasi = avg_durasi - benchmark_durasi

teks_delta_tarif = (
    f"-${abs(delta_tarif):.2f} (Avg: ${benchmark_tarif:.2f})"
    if delta_tarif < 0
    else f"+${delta_tarif:.2f} (Avg: ${benchmark_tarif:.2f})"
)

rata_aktif_ringkas = f"{avg_trip_per_hari / 1_000:,.0f}k/hr"
patokan_trip_ringkas = f"{benchmark_harian_trip / 1_000:,.0f}k"

k1, k2, k3, k4 = st.columns(4, gap="medium")

k1.metric(
    label="Total Perjalanan",
    value=f"{total_trip:,.0f}",
    delta=(
        f"{delta_harian:+.1f}% ({rata_aktif_ringkas} vs {patokan_trip_ringkas})"
    ),
    help=(
        f"Total akumulasi: {total_trip:,.0f} perjalanan. "
        f"Rata-rata harian periode ini adalah {avg_trip_per_hari:,.0f} trip/hari, "
        f"dibandingkan rata-rata keseluruhan {benchmark_harian_trip:,.0f} trip/hari."
    ),
)
k2.metric(
    label="Total Pendapatan",
    value=format_pendapatan_ringkas(total_rev),
    delta=f"Total: ${total_rev:,.0f}",
    delta_color="off",
    help=f"Nilai pendapatan persis pada filter terpilih: ${total_rev:,.2f}",
)
k3.metric(
    label="Rata-rata Tarif",
    value=f"${avg_tarif:.2f}",
    delta=teks_delta_tarif,
    help=(
        f"Selisih tarif rata-rata pada filter ini terhadap rata-rata keseluruhan "
        f"(${benchmark_tarif:.2f})."
    ),
)
k4.metric(
    label="Rata-rata Durasi",
    value=f"{avg_durasi:.1f} mnt",
    delta=f"{delta_durasi:+.1f} mnt (Avg: {benchmark_durasi:.1f}m)",
    delta_color="inverse",
    help=(
        f"Selisih durasi perjalanan terhadap rata-rata keseluruhan ({benchmark_durasi:.1f} menit). "
        "Hijau berarti perjalanan lebih cepat (lancar)."
    ),
)

st.write("")

# ==============================================================================
# 6. NAVIGASI TAB MODULAR
# ==============================================================================
tab1, tab2, tab3, tab4 = st.tabs([
    "📈 Tren Perjalanan & Pendapatan",
    "🔥 Pola 24 Jam & Pembayaran",
    "📍 Lokasi & Rute Terpopuler",
    "🔮 Prediksi Tarif & Waktu",
])

with tab1:
  tab_tren.render(df_filtered, start_dt, urutan_hari)

with tab2:
  tab_jam_sibuk.render(df_filtered, urutan_hari)

with tab3:
  tab_lokasi.render()

with tab4:
  tab_prediksi.render()