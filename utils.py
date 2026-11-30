import duckdb
import pandas as pd
import streamlit as st


@st.cache_resource
def get_connection():
  return duckdb.connect("nyc_taxi.duckdb", read_only=True)


@st.cache_data
def load_all_data():
  con = get_connection()

  # 1. Tabel Rekap Waktu
  df_waktu = con.execute("SELECT * FROM rekap_waktu").df()
  df_waktu["tanggal"] = pd.to_datetime(df_waktu["tanggal"])
  df_waktu["tahun"] = df_waktu["tanggal"].dt.year.astype(str)
  df_waktu["bulan_angka"] = df_waktu["tanggal"].dt.month
  nama_bulan = {
      1: "Jan",
      2: "Feb",
      3: "Mar",
      4: "Apr",
      5: "Mei",
      6: "Jun",
      7: "Jul",
      8: "Agu",
      9: "Sep",
      10: "Okt",
      11: "Nov",
      12: "Des",
  }
  df_waktu["nama_bulan"] = df_waktu["bulan_angka"].map(nama_bulan)
  df_waktu["tipe_hari"] = df_waktu["urutan_hari"].apply(
      lambda x: "Akhir Pekan (Sab–Min)" if x >= 6 else "Hari Kerja (Sen–Jum)"
  )

  # 2. Tabel Lokasi & Rute (siap dipakai untuk tab-tab berikutnya)
  df_asal = con.execute("SELECT * FROM rekap_lokasi_asal").df()
  df_tujuan = con.execute("SELECT * FROM rekap_lokasi_tujuan").df()
  df_rute = con.execute("SELECT * FROM rekap_rute").df()

  return df_waktu, df_asal, df_tujuan, df_rute


def format_pendapatan_ringkas(nilai):
  if nilai >= 1_000_000_000:
    return f"${nilai / 1_000_000_000:.2f} B"
  elif nilai >= 1_000_000:
    return f"${nilai / 1_000_000:.2f} M"
  return f"${nilai:,.0f}"

def rapikan_grafik(fig, tinggi=380, tampilkan_legenda=True, horizontal=False):
  """Memberikan styling sumbu X & Y yang tegas, kontras, dan profesional."""
  fig.update_layout(
      height=tinggi,
      showlegend=tampilkan_legenda,
      plot_bgcolor="rgba(0,0,0,0)",
      paper_bgcolor="rgba(0,0,0,0)",
      font=dict(size=12.5),
      margin=dict(l=15, r=25, t=35, b=15),
  )

  fig.update_xaxes(
      showline=True,
      linewidth=1.5,
      linecolor="rgba(128, 128, 128, 0.45)",
      ticks="outside",
      tickwidth=1.2,
      tickcolor="rgba(128, 128, 128, 0.45)",
      tickfont=dict(size=12),
      title_font=dict(size=13, weight="bold"),
      showgrid=horizontal,  # Grid vertikal muncul jika grafik horizontal
      gridwidth=1,
      gridcolor="rgba(128, 128, 128, 0.18)",
  )

  fig.update_yaxes(
      showline=True,
      linewidth=1.5,
      linecolor="rgba(128, 128, 128, 0.45)",
      ticks="outside",
      tickwidth=1.2,
      tickcolor="rgba(128, 128, 128, 0.45)",
      tickfont=dict(size=12),
      title_font=dict(size=13, weight="bold"),
      showgrid=not horizontal,  # Grid horizontal muncul jika grafik vertikal
      gridwidth=1,
      gridcolor="rgba(128, 128, 128, 0.18)",
      zeroline=True,
      zerolinewidth=1.5,
      zerolinecolor="rgba(128, 128, 128, 0.45)",
  )
  return fig