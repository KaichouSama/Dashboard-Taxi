import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st
from utils import rapikan_grafik


@st.cache_data
def load_data_lokasi():
  """Memuat tabel agregasi lokasi asal, tujuan, dan rute dari DuckDB."""
  con = duckdb.connect("nyc_taxi.duckdb", read_only=True)
  df_asal = con.execute("SELECT * FROM rekap_lokasi_asal").df()
  df_tujuan = con.execute("SELECT * FROM rekap_lokasi_tujuan").df()
  df_rute = con.execute("SELECT * FROM rekap_rute").df()
  con.close()
  return df_asal, df_tujuan, df_rute


def render():
  df_asal, df_tujuan, df_rute = load_data_lokasi()

  st.info(
      "ℹ️ **Catatan Cakupan Data Spasial:** Data lokasi dan rute merupakan"
      " agregasi keseluruhan periode **2019–2020** (tidak terikat filter"
      " tanggal/jam di sidebar)."
  )

  # ============================================================================
  # PANEL KONTROL FILTER WILAYAH (BOROUGH) & JUMLAH TOP ZONA
  # ============================================================================
  with st.container(border=True):
    ctrl_kiri, ctrl_kanan = st.columns([2, 1])
    with ctrl_kiri:
      daftar_borough = sorted([
          b for b in df_asal["borough"].unique() if b not in ["Unknown", "N/A"]
      ])
      pilih_borough = st.multiselect(
          "🏙️ Filter Wilayah (Borough):",
          options=daftar_borough,
          default=daftar_borough,
          key="filter_borough_tab3",
      )
    with ctrl_kanan:
      top_n = st.radio(
          "🔢 Tampilkan Peringkat:",
          [10, 15, 20],
          index=0,
          horizontal=True,
          key="top_n_lokasi",
      )

  if not pilih_borough:
    st.warning("⚠️ Pilih minimal satu wilayah (Borough) untuk menampilkan data.")
    return

  df_asal_f = df_asal[df_asal["borough"].isin(pilih_borough)].copy()
  df_tujuan_f = df_tujuan[df_tujuan["borough"].isin(pilih_borough)].copy()

  # ============================================================================
  # BARIS 1: PROPORSI WILAYAH (BOROUGH) & KARAKTERISTIK JARAK VS TARIF ZONA
  # ============================================================================
  b1_kiri, b1_kanan = st.columns([1, 1.3], gap="medium")

  with b1_kiri:
    # --------------------------------------------------------------------------
    # GRAFIK 1 (KIRI): BAR CHART DISTRIBUSI PENJEMPUTAN PER BOROUGH
    # --------------------------------------------------------------------------
    with st.container(border=True):
      st.subheader("🗽 Volume Penjemputan per Wilayah (Borough)")
      st.caption(
          "Perbandingan total perjalanan berdasarkan wilayah administrasi NYC"
      )

      df_borough = (
          df_asal_f.groupby("borough", as_index=False)
          .agg(
              total_trip=("total_trip", "sum"),
              avg_tarif=("avg_tarif", "mean"),
              avg_jarak=("avg_jarak", "mean"),
          )
          .sort_values("total_trip", ascending=False)
      )

      fig_borough = px.bar(
          df_borough,
          x="borough",
          y="total_trip",
          text_auto=".2s",
          color="borough",
          custom_data=["avg_tarif", "avg_jarak"],
          color_discrete_sequence=[
              "#F7B731",
              "#4B7BEC",
              "#20BF6B",
              "#EB3B5A",
              "#A55EEA",
              "#778CA3",
          ],
      )
      fig_borough.update_traces(
          textposition="outside",
          cliponaxis=False,
          hovertemplate=(
              "<b>%{x}</b><br>"
              "Total Penjemputan: %{y:,.0f}<br>"
              "Rata-rata Tarif: $%{customdata[0]:.2f}<br>"
              "Rata-rata Jarak: %{customdata[1]:.1f} mil<extra></extra>"
          ),
      )
      fig_borough = rapikan_grafik(
          fig_borough, tinggi=370, tampilkan_legenda=False
      )
      fig_borough.update_xaxes(title_text="Wilayah (Borough)")
      fig_borough.update_yaxes(title_text="Total Perjalanan")
      st.plotly_chart(fig_borough, use_container_width=True)

  with b1_kanan:
    # --------------------------------------------------------------------------
    # GRAFIK 2 (KANAN): SCATTER PLOT JARAK TEMPUH VS RATA-RATA TARIF PER ZONA
    # --------------------------------------------------------------------------
    with st.container(border=True):
      st.subheader("📏 Hubungan Jarak Tempuh & Tarif per Zona")
      st.caption(
          "Setiap titik mewakili zona penjemputan — ukuran lingkaran"
          " menunjukkan volume perjalanan"
      )

      # Ambil 60 zona teratas agar titik tidak terlalu padat
      df_scatter = df_asal_f.nlargest(60, "total_trip").copy()

      fig_scatter = px.scatter(
          df_scatter,
          x="avg_jarak",
          y="avg_tarif",
          size="total_trip",
          color="borough",
          hover_name="nama_zona",
          size_max=34,
          custom_data=["total_trip", "avg_tip", "avg_durasi"],
          color_discrete_map={
              "Manhattan": "#F7B731",
              "Queens": "#4B7BEC",
              "Brooklyn": "#20BF6B",
              "Bronx": "#EB3B5A",
              "Staten Island": "#A55EEA",
              "EWR": "#778CA3",
          },
      )
      fig_scatter.update_traces(
          hovertemplate=(
              "<b>%{hovertext}</b> (%{fullData.name})<br>"
              "Total Trip: %{customdata[0]:,.0f}<br>"
              "Rata-rata Jarak: %{x:.2f} mil<br>"
              "Rata-rata Tarif: $%{y:.2f}<br>"
              "Rata-rata Tip: $%{customdata[1]:.2f}<br>"
              "Rata-rata Durasi: %{customdata[2]:.1f} mnt<extra></extra>"
          )
      )
      fig_scatter = rapikan_grafik(
          fig_scatter, tinggi=370, tampilkan_legenda=True
      )
      fig_scatter.update_layout(
          margin=dict(l=15, r=15, t=40, b=15),
          legend=dict(
              orientation="h",
              yanchor="bottom",
              y=1.03,
              xanchor="left",
              x=0,
              title="",
          ),
      )
      fig_scatter.update_xaxes(title_text="Rata-rata Jarak (Mil)")
      fig_scatter.update_yaxes(title_text="Rata-rata Tarif ($)", tickformat="$.0f")
      st.plotly_chart(fig_scatter, use_container_width=True)

  st.write("")

  # ============================================================================
  # BARIS 2: TOP ZONA PENJEMPUTAN (PICKUP) VS TOP ZONA TUJUAN (DROPOFF)
  # ============================================================================
  b2_kiri, b2_kanan = st.columns([1, 1], gap="medium")

  with b2_kiri:
    # --------------------------------------------------------------------------
    # GRAFIK 3 (KIRI): HORIZONTAL BAR TOP ZONA PENJEMPUTAN (PICKUP)
    # --------------------------------------------------------------------------
    with st.container(border=True):
      st.subheader(f"🚕 Top {top_n} Zona Penjemputan (Asal)")
      st.caption(
          "Titik awal keberangkatan penumpang taksi dengan volume tertinggi"
      )

      df_top_asal = (
          df_asal_f.nlargest(top_n, "total_trip")
          .sort_values("total_trip", ascending=True)
          .copy()
      )
      df_top_asal["label_zona"] = (
          df_top_asal["nama_zona"] + " (" + df_top_asal["borough"] + ")"
      )

      fig_asal = px.bar(
          df_top_asal,
          x="total_trip",
          y="label_zona",
          orientation="h",
          text_auto=".2s",
          custom_data=["avg_tarif", "avg_jarak", "avg_tip"],
          color_discrete_sequence=["#F7B731"],
      )
      fig_asal.update_traces(
          textposition="outside",
          cliponaxis=False,
          hovertemplate=(
              "<b>%{y}</b><br>"
              "Total Penjemputan: %{x:,.0f}<br>"
              "Rata-rata Tarif: $%{customdata[0]:.2f}<br>"
              "Rata-rata Jarak: %{customdata[1]:.2f} mil<br>"
              "Rata-rata Tip: $%{customdata[2]:.2f}<extra></extra>"
          ),
      )
      fig_asal = rapikan_grafik(
          fig_asal,
          tinggi=max(380, top_n * 32),
          tampilkan_legenda=False,
          horizontal=True,
      )
      fig_asal.update_layout(margin=dict(l=15, r=45, t=15, b=15))
      fig_asal.update_xaxes(title_text="Total Penjemputan")
      fig_asal.update_yaxes(title_text="")
      st.plotly_chart(fig_asal, use_container_width=True)

  with b2_kanan:
    # --------------------------------------------------------------------------
    # GRAFIK 4 (KANAN): HORIZONTAL BAR TOP ZONA TUJUAN (DROPOFF)
    # --------------------------------------------------------------------------
    with st.container(border=True):
      st.subheader(f"🏁 Top {top_n} Zona Tujuan (Dropoff)")
      st.caption(
          "Destinasi akhir perjalanan penumpang taksi yang paling sering dituju"
      )

      df_top_tujuan = (
          df_tujuan_f.nlargest(top_n, "total_trip")
          .sort_values("total_trip", ascending=True)
          .copy()
      )
      df_top_tujuan["label_zona"] = (
          df_top_tujuan["nama_zona"] + " (" + df_top_tujuan["borough"] + ")"
      )

      fig_tujuan = px.bar(
          df_top_tujuan,
          x="total_trip",
          y="label_zona",
          orientation="h",
          text_auto=".2s",
          custom_data=["avg_tarif", "avg_jarak", "avg_durasi"],
          color_discrete_sequence=["#4B7BEC"],
      )
      fig_tujuan.update_traces(
          textposition="outside",
          cliponaxis=False,
          hovertemplate=(
              "<b>%{y}</b><br>"
              "Total Tujuan: %{x:,.0f}<br>"
              "Rata-rata Tarif: $%{customdata[0]:.2f}<br>"
              "Rata-rata Jarak: %{customdata[1]:.2f} mil<br>"
              "Rata-rata Durasi: %{customdata[2]:.1f} mnt<extra></extra>"
          ),
      )
      fig_tujuan = rapikan_grafik(
          fig_tujuan,
          tinggi=max(380, top_n * 32),
          tampilkan_legenda=False,
          horizontal=True,
      )
      fig_tujuan.update_layout(margin=dict(l=15, r=45, t=15, b=15))
      fig_tujuan.update_xaxes(title_text="Total Penurunan Penumpang")
      fig_tujuan.update_yaxes(title_text="")
      st.plotly_chart(fig_tujuan, use_container_width=True)

  st.write("")

  # ============================================================================
  # BARIS 3: TOP 15 RUTE PERJALANAN TERPOPULER (ASAL -> TUJUAN)
  # ============================================================================
  with st.container(border=True):
    st.subheader("🛣️ Top 15 Rute Perjalanan Terpopuler (Asal → Tujuan)")
    st.caption(
        "Pasangan rute dengan frekuensi perjalanan tertinggi beserta rata-rata"
        " tarif dan waktu tempuhnya"
    )

    df_top_rute = (
        df_rute.head(15)
        .sort_values("total_trip", ascending=True)
        .copy()
    )
    # Persingkat label rute dengan menghapus prefix borough yang berulang jika panjang
    df_top_rute["rute_singkat"] = (
        df_top_rute["asal"].str.replace("Manhattan - ", "", regex=False)
        + "  →  "
        + df_top_rute["tujuan"].str.replace("Manhattan - ", "", regex=False)
    )

    fig_rute = px.bar(
        df_top_rute,
        x="total_trip",
        y="rute_singkat",
        orientation="h",
        text_auto=".2s",
        custom_data=["asal", "tujuan", "avg_tarif", "avg_durasi"],
        color="avg_tarif",
        color_continuous_scale=["#3B4252", "#E67E22", "#F7B731"],
    )
    fig_rute.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate=(
            "<b>%{customdata[0]} → %{customdata[1]}</b><br>"
            "Total Perjalanan: %{x:,.0f}<br>"
            "Rata-rata Tarif: $%{customdata[2]:.2f}<br>"
            "Rata-rata Durasi: %{customdata[3]:.1f} mnt<extra></extra>"
        ),
    )
    fig_rute = rapikan_grafik(
        fig_rute, tinggi=480, tampilkan_legenda=False, horizontal=True
    )
    fig_rute.update_layout(
        margin=dict(l=15, r=50, t=15, b=15),
        coloraxis_colorbar=dict(title="Avg Tarif ($)"),
    )
    fig_rute.update_xaxes(title_text="Total Perjalanan")
    fig_rute.update_yaxes(title_text="")
    st.plotly_chart(fig_rute, use_container_width=True)

  # ============================================================================
  # TABEL DETAIL DATA & EKSPOR CSV (50 RUTE TERPOPULER & DATA ZONA)
  # ============================================================================
  with st.expander("📋 Lihat Rincian 50 Rute Terpopuler & Unduh CSV"):
    df_rute_tabel = df_rute.copy()
    df_rute_tabel.insert(0, "Peringkat", range(1, len(df_rute_tabel) + 1))
    st.dataframe(df_rute_tabel, use_container_width=True, hide_index=True)