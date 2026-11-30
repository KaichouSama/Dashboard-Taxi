from datetime import datetime
import os
import joblib
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st


@st.cache_resource
def load_models():
  """Memuat ketiga model LightGBM berantai dari file .pkl."""
  files = ["distance_model.pkl", "duration_model.pkl", "fare_model.pkl"]
  if not all(os.path.exists(f) for f in files):
    return None, None, None
  m_jarak = joblib.load("distance_model.pkl")
  m_durasi = joblib.load("duration_model.pkl")
  m_tarif = joblib.load("fare_model.pkl")
  return m_jarak, m_durasi, m_tarif


@st.cache_data
def load_daftar_zona():
  """Memuat daftar zona taksi NYC untuk dropdown pilihan lokasi."""
  df_z = pd.read_csv("taxi_zone_lookup.csv")
  df_z = df_z[df_z["LocationID"].between(1, 263)].copy()
  df_z["Borough"] = df_z["Borough"].fillna("Unknown")
  df_z["Zone"] = df_z["Zone"].fillna("Zone " + df_z["LocationID"].astype(str))
  df_z["label"] = (
      df_z["Borough"]
      + " — "
      + df_z["Zone"]
      + " (ID: "
      + df_z["LocationID"].astype(str)
      + ")"
  )
  return df_z.sort_values(["Borough", "Zone"]).reset_index(drop=True)


def jalankan_prediksi_berantai(
    pu_id, do_id, jam, hari, m_jarak, m_durasi, m_tarif
):
  """Menjalankan pipeline prediksi 3 tahap: Jarak -> Durasi -> Tarif."""
  df_in = pd.DataFrame({
      "PULocationID": pd.Series([pu_id], dtype="category"),
      "DOLocationID": pd.Series([do_id], dtype="category"),
      "jam": [jam],
      "hari": pd.Series([hari], dtype="category"),
  })

  # Tahap 1: Prediksi Jarak (mil)
  est_jarak = max(0.2, float(m_jarak.predict(df_in)[0]))
  df_in["avg_jarak"] = est_jarak

  # Tahap 2: Prediksi Durasi (menit)
  est_durasi = max(1.0, float(m_durasi.predict(df_in)[0]))
  df_in["avg_durasi"] = est_durasi

  # Tahap 3: Prediksi Tarif ($)
  est_tarif = max(2.5, float(m_tarif.predict(df_in)[0]))

  return est_jarak, est_durasi, est_tarif


def tukar_lokasi():
  """Callback untuk menukar nilai dropdown lokasi asal dan tujuan."""
  st.session_state["pred_pu"], st.session_state["pred_do"] = (
      st.session_state["pred_do"],
      st.session_state["pred_pu"],
  )


def render():
  m_jarak, m_durasi, m_tarif = load_models()

  if m_jarak is None:
    st.error(
        "⚠️ File model (`distance_model.pkl`, `duration_model.pkl`,"
        " `fare_model.pkl`) belum ditemukan. Jalankan script pelatihan model"
        " terlebih dahulu."
    )
    return

# Perkecil ukuran font angka & delta pada st.metric agar tidak terpotong
  st.markdown(
      """
      <style>
      [data-testid="stMetricValue"] {
          font-size: 1.45rem !important;
      }
      [data-testid="stMetricLabel"] {
          font-size: 0.85rem !important;
      }
      [data-testid="stMetricDelta"] {
          font-size: 0.78rem !important;
      }
      </style>
      """,
      unsafe_allow_html=True,
  )

  df_zona = load_daftar_zona()
  opsi_lokasi = df_zona["label"].tolist()
  map_label_ke_id = dict(zip(df_zona["label"], df_zona["LocationID"]))
  map_id_ke_borough = dict(zip(df_zona["LocationID"], df_zona["Borough"]))

  # Default rute populer: Midtown Center (ID 161) -> Upper East Side South (ID 237)
  idx_default_pu = next(
      (i for i, v in enumerate(opsi_lokasi) if "(ID: 161)" in v), 0
  )
  idx_default_do = next(
      (i for i, v in enumerate(opsi_lokasi) if "(ID: 237)" in v), 1
  )

  # Inisialisasi session state agar tombol tukar lokasi bekerja mulus
  if "pred_pu" not in st.session_state:
    st.session_state["pred_pu"] = opsi_lokasi[idx_default_pu]
  if "pred_do" not in st.session_state:
    st.session_state["pred_do"] = opsi_lokasi[idx_default_do]

  nama_hari_map = {
      1: "Senin",
      2: "Selasa",
      3: "Rabu",
      4: "Kamis",
      5: "Jumat",
      6: "Sabtu",
      7: "Minggu",
  }

  col_input, col_hasil = st.columns([1, 1.65], gap="medium")

  # ============================================================================
  # KOLOM KIRI: FORM INPUT LOKASI & DETEKSI WAKTU OTOMATIS
  # ============================================================================
  with col_input:
    with st.container(border=True):
      st.subheader("🚕 Parameter Perjalanan")
      st.caption(
          "Pilih titik penjemputan dan tujuan — estimasi diperbarui secara"
          " otomatis setiap kali parameter diubah."
      )

      pilih_pu = st.selectbox(
          "📍 Lokasi Penjemputan (Asal):",
          options=opsi_lokasi,
          key="pred_pu",
      )

      # Tombol praktis untuk membalik arah rute (Asal <-> Tujuan)
      st.button(
          "⇄ Tukar Asal & Tujuan",
          on_click=tukar_lokasi,
          use_container_width=True,
      )

      pilih_do = st.selectbox(
          "🏁 Lokasi Tujuan (Dropoff):",
          options=opsi_lokasi,
          key="pred_do",
      )

      st.divider()

      # Deteksi otomatis hari & jam saat ini
      sekarang = datetime.now()
      hari_otomatis = sekarang.isoweekday()
      jam_otomatis = sekarang.hour

      mode_waktu = st.toggle(
          "🕒 Gunakan Waktu Saat Ini (Otomatis)",
          value=True,
          key="pred_auto_time",
      )

      if mode_waktu:
        hari_aktif = hari_otomatis
        jam_aktif = jam_otomatis
        st.info(
            f"📅 **Waktu Otomatis Aktif:** Hari **{nama_hari_map[hari_aktif]}**,"
            f" Pukul **{jam_aktif:02d}:00**"
        )
      else:
        w_kiri, w_kanan = st.columns(2)
        with w_kiri:
          hari_nama_pilih = st.selectbox(
              "Pilih Hari:",
              options=list(nama_hari_map.values()),
              index=hari_otomatis - 1,
              key="pred_hari_manual",
          )
          hari_aktif = [
              k for k, v in nama_hari_map.items() if v == hari_nama_pilih
          ][0]
        with w_kanan:
          jam_aktif = st.slider(
              "Pilih Jam:",
              0,
              23,
              jam_otomatis,
              format="%02d:00",
              key="pred_jam_manual",
          )

    st.write("")

    # Kotak penjelasan singkat alur kerja model (edukatif saat presentasi)
    with st.container(border=True):
      st.markdown("**🧠 Alur Prediksi Berantai (3 Tahap):**")
      st.caption(
          "1. **Tahap 1 (Jarak):** Memprediksi jarak tempuh berdasarkan"
          " pasangan zona asal–tujuan.\n"
          "2. **Tahap 2 (Durasi):** Menggabungkan jarak dengan faktor kepadatan"
          " hari & jam.\n"
          "3. **Tahap 3 (Tarif):** Menghitung estimasi biaya argo dari"
          " kombinasi jarak dan durasi."
      )

  # ============================================================================
  # KOLOM KANAN: HASIL PREDIKSI BERANTAI & SIMULASI RUTE 24 JAM
  # ============================================================================
  pu_id = map_label_ke_id[pilih_pu]
  do_id = map_label_ke_id[pilih_do]

  est_jarak, est_durasi, est_tarif = jalankan_prediksi_berantai(
      pu_id, do_id, jam_aktif, hari_aktif, m_jarak, m_durasi, m_tarif
  )

  # Cek aturan khusus Flat Rate JFK ($52) antara Manhattan <-> JFK Airport (ID 132)
  is_jfk_flat = (
      pu_id == 132 and map_id_ke_borough.get(do_id) == "Manhattan"
  ) or (do_id == 132 and map_id_ke_borough.get(pu_id) == "Manhattan")

  with col_hasil:
    with st.container(border=True):
      st.subheader("📊 Hasil Estimasi Model (LightGBM Pipeline)")
      st.caption(
          f"Hasil prediksi berantai untuk rute **ID {pu_id} → ID {do_id}** pada"
          f" hari **{nama_hari_map[hari_aktif]} pukul {jam_aktif:02d}:00**"
      )

      if pu_id == do_id:
        st.warning(
            "ℹ️ Lokasi asal dan tujuan berada di zona yang sama (perjalanan"
            " jarak dekat di dalam satu kawasan)."
        )

      # 3 Kartu Output Utama (Jarak -> Durasi -> Tarif) tanpa nested container agar tidak terpotong
      k1, k2, k3 = st.columns(3, gap="small")
      with k1:
        st.metric(
            label="1️⃣ Jarak",
            value=f"{est_jarak:.2f} mi",
            delta=f"{est_jarak * 1.609:.2f} km",
            delta_color="off",
            border=True,
        )
      with k2:
        kecepatan_rata = (
            (est_jarak / (est_durasi / 60.0)) if est_durasi > 0 else 0
        )
        st.metric(
            label="2️⃣ Durasi",
            value=f"{est_durasi:.1f} m",
            delta=f"{kecepatan_rata:.1f} mph",
            delta_color="off",
            border=True,
        )
      with k3:
        tarif_tampil = 52.00 if is_jfk_flat else est_tarif
        st.metric(
            label="3️⃣ Tarif Argo",
            value=f"${tarif_tampil:.2f}",
            delta="JFK Flat Rate" if is_jfk_flat else "Standard Rate",
            delta_color="normal" if is_jfk_flat else "off",
            border=True,
        )

      if is_jfk_flat:
        st.info(
            "✈️ **Info Regulasi NYC TLC:** Rute antara **Manhattan** dan"
            " **Bandara JFK** dikenakan tarif tetap resmi sebesar **$52.00**"
            f" (estimasi argo reguler model: ${est_tarif:.2f}), belum termasuk"
            " tol dan tip."
        )
      else:
        st.caption(
            "💡 *Catatan: Estimasi tarif merupakan tarif dasar argo (fare"
            " amount) sebelum biaya tol, pajak tambahan (MTA/Congestion), dan"
            " tip.*"
        )

    st.write("")

    # --------------------------------------------------------------------------
    # GRAFIK SIMULASI TARIF & DURASI RUTE INI SEPANJANG 24 JAM (00:00 - 23:00)
    # --------------------------------------------------------------------------
    with st.container(border=True):
      st.subheader(
          f"📈 Simulasi Rute Sepanjang 24 Jam ({nama_hari_map[hari_aktif]})"
      )
      st.caption(
          "Perbandingan estimasi biaya argo (garis emas, sumbu kiri) dan waktu"
          " tempuh (garis biru, sumbu kanan) pada rute ini di setiap jam."
      )

      # Prediksi batch 24 jam sekaligus (< 10 ms)
      df_24jam = pd.DataFrame({
          "PULocationID": pd.Series([pu_id] * 24, dtype="category"),
          "DOLocationID": pd.Series([do_id] * 24, dtype="category"),
          "jam": list(range(24)),
          "hari": pd.Series([hari_aktif] * 24, dtype="category"),
      })
      df_24jam["avg_jarak"] = m_jarak.predict(df_24jam).clip(min=0.2)
      df_24jam["avg_durasi"] = m_durasi.predict(
          df_24jam[["PULocationID", "DOLocationID", "jam", "hari", "avg_jarak"]]
      ).clip(min=1.0)
      df_24jam["avg_tarif"] = m_tarif.predict(
          df_24jam[[
              "PULocationID",
              "DOLocationID",
              "jam",
              "hari",
              "avg_jarak",
              "avg_durasi",
          ]]
      ).clip(min=2.5)
      df_24jam["label_jam"] = df_24jam["jam"].apply(lambda x: f"{x:02d}:00")

      fig_sim = make_subplots(specs=[[{"secondary_y": True}]])
      fig_sim.add_trace(
          go.Scatter(
              x=df_24jam["label_jam"],
              y=df_24jam["avg_tarif"],
              name="Estimasi Tarif ($)",
              mode="lines+markers",
              line=dict(color="#F7B731", width=2.8),
              marker=dict(size=6),
              hovertemplate=(
                  "<b>Pukul %{x}</b><br>Estimasi Tarif: $%{y:.2f}<extra></extra>"
              ),
          ),
          secondary_y=False,
      )
      fig_sim.add_trace(
          go.Scatter(
              x=df_24jam["label_jam"],
              y=df_24jam["avg_durasi"],
              name="Estimasi Durasi (Menit)",
              mode="lines+markers",
              line=dict(color="#4B7BEC", width=2.8, dash="dot"),
              marker=dict(size=6),
              hovertemplate=(
                  "<b>Pukul %{x}</b><br>Estimasi Durasi: %{y:.1f}"
                  " mnt<extra></extra>"
              ),
          ),
          secondary_y=True,
      )

      # Penanda vertikal jam keberangkatan aktif menggunakan indeks integer (0-23)
      fig_sim.add_vline(
          x=jam_aktif,
          line_width=1.8,
          line_dash="dash",
          line_color="#20BF6B",
          annotation_text=f"Dipilih ({jam_aktif:02d}:00)",
          annotation_position="top left",
          annotation_font_color="#20BF6B",
      )

      fig_sim.update_layout(
          height=320,
          hovermode="x unified",
          plot_bgcolor="rgba(0,0,0,0)",
          paper_bgcolor="rgba(0,0,0,0)",
          margin=dict(l=15, r=15, t=35, b=15),
          legend=dict(
              orientation="h",
              yanchor="bottom",
              y=1.03,
              xanchor="left",
              x=0,
              title="",
          ),
      )
      fig_sim.update_xaxes(
          title_text="Jam Keberangkatan",
          showline=True,
          linewidth=1.5,
          linecolor="rgba(128, 128, 128, 0.5)",
          ticks="outside",
          showgrid=False,
      )
      fig_sim.update_yaxes(
          title_text="Tarif ($)",
          tickformat="$.0f",
          title_font=dict(color="#D4941A", size=12.5),
          tickfont=dict(color="#D4941A", size=11.5),
          showline=True,
          linewidth=2,
          linecolor="#F7B731",
          gridcolor="rgba(128,128,128,0.18)",
          secondary_y=False,
      )
      fig_sim.update_yaxes(
          title_text="Durasi (Menit)",
          ticksuffix=" m",
          title_font=dict(color="#3867D6", size=12.5),
          tickfont=dict(color="#3867D6", size=11.5),
          showline=True,
          linewidth=2,
          linecolor="#4B7BEC",
          showgrid=False,
          secondary_y=True,
      )
      st.plotly_chart(fig_sim, use_container_width=True)

      # Ringkasan jam termurah & tercepat pada hari tersebut
      idx_cepat = df_24jam["avg_durasi"].idxmin()
      idx_macet = df_24jam["avg_durasi"].idxmax()
      st.caption(
          f"⏱️ **Insight Rute ({nama_hari_map[hari_aktif]}):** Waktu tempuh"
          f" tercepat pada pukul **{df_24jam.loc[idx_cepat, 'label_jam']}**"
          f" (~{df_24jam.loc[idx_cepat, 'avg_durasi']:.1f} mnt) dan paling padat"
          f" pada pukul **{df_24jam.loc[idx_macet, 'label_jam']}**"
          f" (~{df_24jam.loc[idx_macet, 'avg_durasi']:.1f} mnt)."
      )