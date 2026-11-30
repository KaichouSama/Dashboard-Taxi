import pandas as pd
import plotly.express as px
import streamlit as st
from utils import rapikan_grafik


def render(df_filtered, start_dt, urutan_hari):
  jumlah_tgl_unik = df_filtered["tanggal"].nunique()
  tahun_unik = sorted(df_filtered["tahun"].unique())
  multi_tahun = len(tahun_unik) > 1

  # ============================================================================
  # PANEL KONTROL GRAFIK ADAPTIF (METRIK UTAMA & GRANULARITAS WAKTU)
  # ============================================================================
  with st.container(border=True):
    if jumlah_tgl_unik == 1:
      metrik_pilihan = st.radio(
          "📊 Pilih Metrik Utama:",
          ["Jumlah Perjalanan", "Total Pendapatan ($)"],
          horizontal=True,
      )
      granularity = "Per Jam"
    else:
      ctrl_kiri, ctrl_kanan = st.columns(2)
      with ctrl_kiri:
        metrik_pilihan = st.radio(
            "📊 Pilih Metrik Utama:",
            ["Jumlah Perjalanan", "Total Pendapatan ($)"],
            horizontal=True,
        )
      with ctrl_kanan:
        if jumlah_tgl_unik <= 7:
          opsi_gran = ["Per Jam (Detail)", "Harian"]
          default_idx = 0
        else:
          opsi_gran = ["Harian"]
          if jumlah_tgl_unik > 7:
            opsi_gran.append("Mingguan")
          if jumlah_tgl_unik > 31:
            opsi_gran.append("Bulanan")
          default_idx = 0 if jumlah_tgl_unik <= 14 else len(opsi_gran) - 1

        granularity = st.radio(
            "🗓️ Pengelompokan Tren Waktu:",
            opsi_gran,
            index=default_idx,
            horizontal=True,
        )

  kolom_nilai = (
      "total_trip"
      if metrik_pilihan == "Jumlah Perjalanan"
      else "total_pendapatan"
  )
  format_angka = ",.0f" if kolom_nilai == "total_trip" else "$,.0f"

  # ============================================================================
  # BARIS 1: VISUALISASI UTAMA (MODE 1 HARI TUNGGAL VS MULTI-HARI)
  # ============================================================================
  if jumlah_tgl_unik == 1:
    # --------------------------------------------------------------------------
    # GRAFIK 1A: AREA CHART POLA PER JAM (KHUSUS JIKA FILTER HANYA 1 TANGGAL)
    # --------------------------------------------------------------------------
    with st.container(border=True):
      hari_tunggal = df_filtered["nama_hari"].iloc[0]
      st.subheader(
          f"⏰ Tren {metrik_pilihan} per Jam — {hari_tunggal},"
          f" {start_dt.strftime('%d %b %Y')}"
      )
      st.caption(
          "Menampilkan fluktuasi aktivitas taksi sepanjang 24 jam pada tanggal"
          " terpilih (pukul 00:00 hingga 23:00)."
      )

      df_jam_single = (
          df_filtered.groupby("jam", as_index=False)[kolom_nilai]
          .sum()
          .sort_values("jam")
      )
      fig_single = px.area(
          df_jam_single,
          x="jam",
          y=kolom_nilai,
          markers=True,
          color_discrete_sequence=["#F7B731"],
          labels={"jam": "Jam", kolom_nilai: metrik_pilihan},
      )
      fig_single.update_traces(
          line=dict(width=2.6),
          marker=dict(size=7),
          fillcolor="rgba(247, 183, 49, 0.22)",
          hovertemplate=f"<b>Jam %{{x:02d}}:00</b><br>{metrik_pilihan}: %{{y:{format_angka}}}<extra></extra>",
      )
      fig_single = rapikan_grafik(
          fig_single, tinggi=400, tampilkan_legenda=False
      )
      fig_single.update_layout(hovermode="x unified")
      fig_single.update_xaxes(title_text="Jam (00:00 – 23:00)", dtick=1)
      fig_single.update_yaxes(title_text=metrik_pilihan)
      st.plotly_chart(fig_single, use_container_width=True)

  else:
    col_kiri, col_kanan = st.columns([1, 1], gap="medium")

    with col_kiri:
      # ------------------------------------------------------------------------
      # GRAFIK 1B (KIRI): TREN WAKTU ADAPTIF (BAR <= 5 TITIK | AREA > 5 TITIK)
      # ------------------------------------------------------------------------
      with st.container(border=True):
        st.subheader(f"📈 Tren {metrik_pilihan} ({granularity})")
        st.caption(
            f"Menunjukkan perubahan {metrik_pilihan.lower()} sepanjang"
            f" {jumlah_tgl_unik} hari terpilih — garis putus-putus merah"
            " menandai awal penerapan Lockdown NYC (22 Mar 2020)."
        )

        df_tren = df_filtered.copy()
        if granularity == "Per Jam (Detail)":
          df_tren["periode"] = df_tren["tanggal"] + pd.to_timedelta(
              df_tren["jam"], unit="h"
          )
          hover_fmt = "%d %b %Y, %H:00"
        elif granularity == "Bulanan":
          df_tren["periode"] = (
              df_tren["tanggal"].dt.to_period("M").dt.to_timestamp()
          )
          hover_fmt = "%b %Y"
        elif granularity == "Mingguan":
          df_tren["minggu_ke"] = df_tren["tanggal"].dt.to_period("W")
          df_tren["periode"] = df_tren.groupby("minggu_ke")[
              "tanggal"
          ].transform("min")
          hover_fmt = "Minggu %d %b %Y"
        else:
          df_tren["periode"] = df_tren["tanggal"]
          hover_fmt = "%d %b %Y"

        df_line = (
            df_tren.groupby("periode", as_index=False)[kolom_nilai]
            .sum()
            .sort_values("periode")
        )

        # Jika titik waktu <= 5 (misal 2–5 hari), gunakan Bar Chart agar tidak kaku
        if len(df_line) <= 5:
          df_line["label_tgl"] = df_line["periode"].dt.strftime("%d %b")
          fig_tren = px.bar(
              df_line,
              x="label_tgl",
              y=kolom_nilai,
              text_auto=".3s",
              color_discrete_sequence=["#F7B731"],
          )
          fig_tren.update_traces(
              textposition="outside",
              cliponaxis=False,
              width=0.45,
              hovertemplate=f"<b>%{{x}}</b><br>{metrik_pilihan}: %{{y:{format_angka}}}<extra></extra>",
          )
        else:
          # Jika titik waktu > 5, gunakan Area Chart + garis penanda Lockdown NYC
          fig_tren = px.area(
              df_line,
              x="periode",
              y=kolom_nilai,
              markers=(len(df_line) <= 80),
              color_discrete_sequence=["#F7B731"],
          )
          fig_tren.update_traces(
              line=dict(width=2.3),
              marker=dict(size=5),
              fillcolor="rgba(247, 183, 49, 0.20)",
              hovertemplate=f"<b>%{{x|{hover_fmt}}}</b><br>{metrik_pilihan}: %{{y:{format_angka}}}<extra></extra>",
          )

          lockdown_dt = pd.to_datetime("2020-03-22")
          if (
              df_line["periode"].min()
              <= lockdown_dt
              <= df_line["periode"].max()
          ):
            fig_tren.add_vline(
                x=lockdown_dt.timestamp() * 1000,
                line_width=1.5,
                line_dash="dash",
                line_color="#EB3B5A",
                annotation_text="Lockdown NYC (22 Mar 2020)",
                annotation_position="top left",
                annotation_font_color="#EB3B5A",
            )

        fig_tren = rapikan_grafik(
            fig_tren, tinggi=380, tampilkan_legenda=False
        )
        fig_tren.update_layout(hovermode="x unified")
        fig_tren.update_xaxes(title_text="Periode Waktu")
        fig_tren.update_yaxes(title_text=metrik_pilihan)
        st.plotly_chart(fig_tren, use_container_width=True)

    with col_kanan:
      # ------------------------------------------------------------------------
      # GRAFIK 2 (KANAN): BAR CHART DISTRIBUSI PER HARI (SENIN–MINGGU)
      # ------------------------------------------------------------------------
      with st.container(border=True):
        st.subheader(f"📊 {metrik_pilihan} per Hari")
        df_hari = (
            df_filtered.groupby(["urutan_hari", "nama_hari"], as_index=False)[
                kolom_nilai
            ]
            .sum()
            .sort_values("urutan_hari")
        )

        # Tandai hari dengan volume tertinggi menggunakan warna emas (#F7B731)
        idx_max = df_hari[kolom_nilai].idxmax()
        hari_puncak = df_hari.loc[idx_max, "nama_hari"]
        persen_puncak = (
            df_hari.loc[idx_max, kolom_nilai] / df_hari[kolom_nilai].sum()
        ) * 100
        st.caption(
            f"Akumulasi aktivitas berdasarkan nama hari — batang berwarna emas"
            f" menandai hari tersibuk (**{hari_puncak}**, menyumbang"
            f" **{persen_puncak:.1f}%** dari total periode)."
        )

        df_hari["kategori"] = df_hari["nama_hari"].apply(
            lambda x: "Tertinggi" if x == hari_puncak else "Normal"
        )
        fig_kanan = px.bar(
            df_hari,
            x="nama_hari",
            y=kolom_nilai,
            color="kategori",
            text_auto=".2s",
            category_orders={"nama_hari": urutan_hari},
            color_discrete_map={"Tertinggi": "#F7B731", "Normal": "#3B4252"},
        )
        fig_kanan.update_traces(
            textposition="outside",
            cliponaxis=False,
            marker_line_width=0,
            hovertemplate=f"<b>%{{x}}</b><br>{metrik_pilihan}: %{{y:{format_angka}}}<extra></extra>",
        )
        fig_kanan = rapikan_grafik(
            fig_kanan, tinggi=380, tampilkan_legenda=False
        )
        fig_kanan.update_xaxes(title_text="Hari dalam Seminggu")
        fig_kanan.update_yaxes(title_text=metrik_pilihan)
        st.plotly_chart(fig_kanan, use_container_width=True)

    st.write("")

    # ==========================================================================
    # BARIS 2: VISUALISASI PERBANDINGAN SEJAJAR (TAHUNAN & TIPE HARI)
    # ==========================================================================
    comp_kiri, comp_kanan = st.columns([1, 1], gap="medium")

    with comp_kiri:
      # ------------------------------------------------------------------------
      # GRAFIK 3 (KIRI): GROUPED BAR PERBANDINGAN BULANAN (2019 VS 2020)
      # ------------------------------------------------------------------------
      with st.container(border=True):
        if multi_tahun:
          st.subheader("⚖️ Perbandingan Tahunan (2019 vs 2020)")
          st.caption(
              "Membandingkan performa bulanan 2019 (emas) vs 2020 (biru) —"
              " terlihat penurunan tajam mulai Maret 2020 akibat dampak"
              " pandemi COVID-19."
          )
          df_yoy = (
              df_filtered.groupby(
                  ["bulan_angka", "nama_bulan", "tahun"], as_index=False
              )[kolom_nilai]
              .sum()
              .sort_values("bulan_angka")
          )
          fig_yoy = px.bar(
              df_yoy,
              x="nama_bulan",
              y=kolom_nilai,
              color="tahun",
              barmode="group",
              text_auto=".2s",
              color_discrete_map={"2019": "#F7B731", "2020": "#4B7BEC"},
          )
          fig_yoy.update_traces(
              textposition="outside",
              cliponaxis=False,
              hovertemplate=f"<b>%{{x}} %{{fullData.name}}</b><br>{metrik_pilihan}: %{{y:{format_angka}}}<extra></extra>",
          )
        else:
          # Jika hanya 1 tahun terpilih, tampilkan distribusi bulanan tahun tersebut
          tahun_aktif = tahun_unik[0]
          st.subheader(f"📅 Distribusi Bulanan Tahun {tahun_aktif}")
          st.caption(
              f"Total akumulasi {metrik_pilihan.lower()} per bulan khusus pada"
              f" tahun {tahun_aktif}."
          )
          df_bulanan_tunggal = (
              df_filtered.groupby(["bulan_angka", "nama_bulan"], as_index=False)[
                  kolom_nilai
              ]
              .sum()
              .sort_values("bulan_angka")
          )
          fig_yoy = px.bar(
              df_bulanan_tunggal,
              x="nama_bulan",
              y=kolom_nilai,
              text_auto=".2s",
              color_discrete_sequence=["#F7B731"],
          )
          fig_yoy.update_traces(
              textposition="outside",
              cliponaxis=False,
              hovertemplate=f"<b>Bulan %{{x}} ({tahun_aktif})</b><br>{metrik_pilihan}: %{{y:{format_angka}}}<extra></extra>",
          )

        fig_yoy = rapikan_grafik(
            fig_yoy, tinggi=380, tampilkan_legenda=multi_tahun
        )
        fig_yoy.update_layout(
            margin=dict(l=15, r=15, t=40, b=15),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.03,
                xanchor="left",  # Posisi kiri atas agar tidak menabrak toolbar kanan
                x=0,
                title="",
            ),
        )
        fig_yoy.update_xaxes(title_text="Bulan")
        fig_yoy.update_yaxes(title_text=metrik_pilihan)
        st.plotly_chart(fig_yoy, use_container_width=True)

    with comp_kanan:
      # ------------------------------------------------------------------------
      # GRAFIK 4 (KANAN): BAR CHART RATA-RATA HARIAN (HARI KERJA VS AKHIR PEKAN)
      # ------------------------------------------------------------------------
      with st.container(border=True):
        st.subheader("🔄 Rata-rata Harian: Hari Kerja vs Akhir Pekan")
        st.caption(
            "Membandingkan rata-rata volume per hari antara hari kerja"
            " (Senin–Jumat) dan akhir pekan (Sabtu–Minggu) agar adil meski"
            " jumlah harinya berbeda (5 vs 2 hari)."
        )

        # Hitung total per tanggal lebih dulu, lalu dirata-ratakan per kategori hari
        df_per_tgl = df_filtered.groupby(
            ["tanggal", "tahun", "tipe_hari"], as_index=False
        )[kolom_nilai].sum()

        if multi_tahun:
          df_avg_tipe = df_per_tgl.groupby(
              ["tahun", "tipe_hari"], as_index=False
          )[kolom_nilai].mean()
          fig_tipe = px.bar(
              df_avg_tipe,
              x="tipe_hari",
              y=kolom_nilai,
              color="tahun",
              barmode="group",
              text_auto=".2s",
              color_discrete_map={"2019": "#F7B731", "2020": "#4B7BEC"},
          )
          fig_tipe.update_traces(
              textposition="outside",
              cliponaxis=False,
              hovertemplate=f"<b>%{{x}} (%{{fullData.name}})</b><br>Rata-rata {metrik_pilihan}/Hari: %{{y:{format_angka}}}<extra></extra>",
          )
        else:
          df_avg_tipe = df_per_tgl.groupby("tipe_hari", as_index=False)[
              kolom_nilai
          ].mean()
          fig_tipe = px.bar(
              df_avg_tipe,
              x="tipe_hari",
              y=kolom_nilai,
              color="tipe_hari",
              text_auto=".2s",
              color_discrete_map={
                  "Hari Kerja (Sen–Jum)": "#F7B731",
                  "Akhir Pekan (Sab–Min)": "#4B7BEC",
              },
          )
          fig_tipe.update_traces(
              textposition="outside",
              cliponaxis=False,
              hovertemplate=f"<b>%{{x}}</b><br>Rata-rata {metrik_pilihan}/Hari: %{{y:{format_angka}}}<extra></extra>",
          )

        fig_tipe = rapikan_grafik(
            fig_tipe, tinggi=380, tampilkan_legenda=multi_tahun
        )
        fig_tipe.update_layout(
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
        fig_tipe.update_xaxes(title_text="Kategori Hari")
        fig_tipe.update_yaxes(title_text=f"Rata-rata {metrik_pilihan}/Hari")
        st.plotly_chart(fig_tipe, use_container_width=True)

  # ============================================================================
  # TABEL DETAIL DATA & EKSPOR CSV
  # ============================================================================
  with st.expander("📋 Lihat Rincian Data & Unduh CSV"):
    df_tabel = (
        df_filtered.groupby(
            ["tanggal", "nama_hari", "tipe_hari"], as_index=False
        )
        .agg(
            total_trip=("total_trip", "sum"),
            total_pendapatan=("total_pendapatan", "sum"),
            avg_tarif=("avg_tarif", "mean"),
            avg_durasi=("avg_durasi", "mean"),
        )
        .sort_values("tanggal")
    )
    df_tabel["tanggal"] = df_tabel["tanggal"].dt.strftime("%Y-%m-%d")
    df_tabel["avg_tarif"] = df_tabel["avg_tarif"].round(2)
    df_tabel["avg_durasi"] = df_tabel["avg_durasi"].round(2)
    st.dataframe(df_tabel, use_container_width=True, hide_index=True)