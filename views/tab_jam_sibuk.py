import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from utils import rapikan_grafik


def render(df_filtered, urutan_hari):
  # ============================================================================
  # BARIS 1: HEATMAP KEPADATAN JAM SIBUK (HARI VS 24 JAM)
  # ============================================================================
  with st.container(border=True):
    head_kiri, head_kanan = st.columns([2, 1])
    with head_kiri:
      st.subheader("🔥 Peta Kepadatan Jam Sibuk (Hari vs 24 Jam)")
      st.caption(
          "Memetakan kombinasi hari dan jam paling ramai — kotak berwarna"
          " emas terang menunjukkan puncak permintaan, sedangkan warna gelap"
          " menunjukkan jam sepi."
      )
    with head_kanan:
      metrik_hm = st.radio(
          "Metrik Heatmap:",
          ["Jumlah Perjalanan", "Total Pendapatan ($)"],
          horizontal=True,
          key="hm_metrik",
      )

    kolom_hm = (
        "total_trip"
        if metrik_hm == "Jumlah Perjalanan"
        else "total_pendapatan"
    )
    fmt_hm = ",.0f" if kolom_hm == "total_trip" else "$,.0f"

    df_hm = df_filtered.groupby(
        ["urutan_hari", "nama_hari", "jam"], as_index=False
    )[kolom_hm].sum()

    # Pivot menjadi matriks Hari (baris) x Jam 0-23 (kolom)
    hari_aktif = [
        h for h in urutan_hari if h in df_hm["nama_hari"].unique()
    ]
    matriks_hm = (
        df_hm.pivot(index="nama_hari", columns="jam", values=kolom_hm)
        .reindex(hari_aktif)
        .fillna(0)
    )

    fig_hm = px.imshow(
        matriks_hm,
        labels=dict(x="Jam (00:00 – 23:00)", y="Hari", color=metrik_hm),
        x=[f"{j:02d}:00" for j in matriks_hm.columns],
        y=matriks_hm.index,
        aspect="auto",
        color_continuous_scale=[
            [0.0, "#141822"],
            [0.35, "#2C3E50"],
            [0.7, "#E67E22"],
            [1.0, "#F7B731"],
        ],
    )
    fig_hm.update_traces(
        hovertemplate=(
            "<b>%{y} — Pukul %{x}</b><br>"
            f"{metrik_hm}: %{{z:{fmt_hm}}}<extra></extra>"
        )
    )
    fig_hm.update_layout(
        height=340,
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(title="", side="bottom"),
        yaxis=dict(title=""),
        coloraxis_colorbar=dict(title=""),
    )
    st.plotly_chart(fig_hm, use_container_width=True)

  st.write("")

  # ============================================================================
  # BARIS 2: PROFIL RATA-RATA TARIF & DURASI PER JAM
  # ============================================================================
  with st.container(border=True):
    df_jam_stat = (
        df_filtered.groupby("jam", as_index=False)
        .agg(
            avg_tarif=("avg_tarif", "mean"),
            avg_durasi=("avg_durasi", "mean"),
        )
        .sort_values("jam")
    )
    df_jam_stat["label_jam"] = df_jam_stat["jam"].apply(lambda x: f"{x:02d}:00")
    jumlah_jam = len(df_jam_stat)

    fig_dual = make_subplots(specs=[[{"secondary_y": True}]])

    if jumlah_jam <= 5:
      # Mode rentang pendek (1–5 jam): Grouped Bar Chart
      judul_jam = (
          f"Pukul {df_jam_stat['label_jam'].iloc[0]}"
          if jumlah_jam == 1
          else (
              f"Pukul {df_jam_stat['label_jam'].iloc[0]} –"
              f" {df_jam_stat['label_jam'].iloc[-1]}"
          )
      )
      st.subheader(f"⏱️ Perbandingan Tarif & Durasi ({judul_jam})")
      st.caption(
          "Batang emas menunjukkan rata-rata biaya argo (sumbu kiri) dan"
          " batang biru menunjukkan rata-rata waktu tempuh perjalanan (sumbu"
          " kanan)."
      )

      fig_dual.add_trace(
          go.Bar(
              x=df_jam_stat["label_jam"],
              y=df_jam_stat["avg_tarif"],
              name="Rata-rata Tarif ($)",
              marker_color="#F7B731",
              text=df_jam_stat["avg_tarif"].apply(lambda v: f"${v:.2f}"),
              textposition="outside",
              cliponaxis=False,
              width=0.28 if jumlah_jam == 1 else 0.34,
              offsetgroup=0,
              hovertemplate=(
                  "<b>Pukul %{x}</b><br>Rata-rata Tarif: $%{y:.2f}<extra></extra>"
              ),
          ),
          secondary_y=False,
      )
      fig_dual.add_trace(
          go.Bar(
              x=df_jam_stat["label_jam"],
              y=df_jam_stat["avg_durasi"],
              name="Rata-rata Durasi (Menit)",
              marker_color="#4B7BEC",
              text=df_jam_stat["avg_durasi"].apply(lambda v: f"{v:.1f} mnt"),
              textposition="outside",
              cliponaxis=False,
              width=0.28 if jumlah_jam == 1 else 0.34,
              offsetgroup=1,
              hovertemplate=(
                  "<b>Pukul %{x}</b><br>Rata-rata Durasi: %{y:.1f}"
                  " mnt<extra></extra>"
              ),
          ),
          secondary_y=True,
      )
      fig_dual.update_layout(
          barmode="group", bargap=0.35 if jumlah_jam == 1 else 0.25
      )
      fig_dual.update_yaxes(
          range=[0, df_jam_stat["avg_tarif"].max() * 1.25], secondary_y=False
      )
      fig_dual.update_yaxes(
          range=[0, df_jam_stat["avg_durasi"].max() * 1.35], secondary_y=True
      )

    else:
      # Mode rentang panjang (> 5 jam): Dual-Axis Line Chart
      st.subheader("⏱️ Dinamika Rata-rata Tarif ($) & Durasi (Menit) per Jam")
      st.caption(
          "Membandingkan fluktuasi biaya argo (garis emas, sumbu kiri) dan"
          " lama perjalanan/kemacetan (garis biru, sumbu kanan). Gunakan filter"
          " Jenis Tarif di sidebar untuk melihat perbedaan perjalanan dalam"
          " kota vs bandara."
      )

      fig_dual.add_trace(
          go.Scatter(
              x=df_jam_stat["label_jam"],
              y=df_jam_stat["avg_tarif"],
              name="Rata-rata Tarif ($)",
              mode="lines+markers",
              line=dict(color="#F7B731", width=3),
              marker=dict(size=7),
              hovertemplate=(
                  "<b>Pukul %{x}</b><br>Rata-rata Tarif: $%{y:.2f}<extra></extra>"
              ),
          ),
          secondary_y=False,
      )
      fig_dual.add_trace(
          go.Scatter(
              x=df_jam_stat["label_jam"],
              y=df_jam_stat["avg_durasi"],
              name="Rata-rata Durasi (Menit)",
              mode="lines+markers",
              line=dict(color="#4B7BEC", width=3, dash="dot"),
              marker=dict(size=7),
              hovertemplate=(
                  "<b>Pukul %{x}</b><br>Rata-rata Durasi: %{y:.1f}"
                  " mnt<extra></extra>"
              ),
          ),
          secondary_y=True,
      )
      fig_dual.update_layout(hovermode="x unified")

    # Styling Sumbu X & Y yang tegas dan kontras
    fig_dual.update_layout(
        height=370,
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
            font=dict(size=12.5),
        ),
    )
    fig_dual.update_xaxes(
        title_text="Jam Operasional",
        title_font=dict(size=12.5),
        showline=True,
        linewidth=1.5,
        linecolor="rgba(128, 128, 128, 0.5)",
        ticks="outside",
        tickwidth=1.2,
        tickcolor="rgba(128, 128, 128, 0.5)",
        tickfont=dict(size=12),
        showgrid=False,
    )
    fig_dual.update_yaxes(
        title_text="Rata-rata Tarif ($)",
        title_font=dict(color="#D4941A", size=13),
        tickfont=dict(color="#D4941A", size=12),
        tickformat="$.0f",
        showline=True,
        linewidth=2,
        linecolor="#F7B731",
        ticks="outside",
        tickcolor="#F7B731",
        showgrid=True,
        gridwidth=1,
        gridcolor="rgba(128, 128, 128, 0.18)",
        secondary_y=False,
    )
    fig_dual.update_yaxes(
        title_text="Rata-rata Durasi (Menit)",
        title_font=dict(color="#3867D6", size=13),
        tickfont=dict(color="#3867D6", size=12),
        tickformat=".0f",
        ticksuffix=" m",
        showline=True,
        linewidth=2,
        linecolor="#4B7BEC",
        ticks="outside",
        tickcolor="#4B7BEC",
        showgrid=False,
        secondary_y=True,
    )
    st.plotly_chart(fig_dual, use_container_width=True)

  st.write("")

  # ============================================================================
  # BARIS 3: ANALISIS PEMBAYARAN & JENIS TARIF (RATECODE)
  # ============================================================================
  col_bayar, col_tarif = st.columns([1, 1], gap="medium")

  with col_bayar:
    # --------------------------------------------------------------------------
    # GRAFIK 3 (KIRI): DONUT CHART PROPORSI METODE PEMBAYARAN
    # --------------------------------------------------------------------------
    with st.container(border=True):
      st.subheader("💳 Proporsi Metode Pembayaran")
      st.caption(
          "Persentase pilihan pembayaran penumpang — transaksi non-tunai"
          " (Credit card) mendominasi dibanding tunai (Cash)."
      )

      df_bayar = (
          df_filtered.groupby("metode_bayar", as_index=False)
          .agg(
              total_trip=("total_trip", "sum"),
              total_pendapatan=("total_pendapatan", "sum"),
              avg_tarif=("avg_tarif", "mean"),
          )
          .sort_values("total_trip", ascending=False)
      )

      total_semua = df_bayar["total_trip"].sum()
      df_bayar["label_legenda"] = df_bayar.apply(
          lambda r: (
              f"{r['metode_bayar']} ({(r['total_trip'] / total_semua) * 100:.2f}%)"
          ),
          axis=1,
      )

      fig_bayar = px.pie(
          df_bayar,
          names="label_legenda",
          values="total_trip",
          hole=0.52,
          color="metode_bayar",
          color_discrete_map={
              "Credit card": "#F7B731",
              "Cash": "#4B7BEC",
              "No charge": "#20BF6B",
              "Dispute": "#EB3B5A",
          },
      )
      fig_bayar.update_traces(
          textposition="inside",
          textinfo="percent",
          hovertemplate=(
              "<b>%{label}</b><br>"
              "Perjalanan: %{value:,.0f}<extra></extra>"
          ),
      )
      fig_bayar.update_layout(
          height=360,
          showlegend=True,
          uniformtext_minsize=11,
          uniformtext_mode="hide",
          legend=dict(
              orientation="h",
              yanchor="top",
              y=-0.05,
              xanchor="center",
              x=0.5,
              title="",
          ),
          plot_bgcolor="rgba(0,0,0,0)",
          paper_bgcolor="rgba(0,0,0,0)",
          margin=dict(l=10, r=10, t=10, b=45),
      )
      st.plotly_chart(fig_bayar, use_container_width=True)

  with col_tarif:
    # --------------------------------------------------------------------------
    # GRAFIK 4 (KANAN): HORIZONTAL BAR DISTRIBUSI JENIS TARIF (RATECODE)
    # --------------------------------------------------------------------------
    with st.container(border=True):
      st.subheader("🏷️ Distribusi Jenis Tarif (Ratecode)")
      st.caption(
          "Jumlah perjalanan per kategori tarif NYC TLC — arahkan kursor ke"
          " batang untuk membandingkan rata-rata tarif dalam kota (Standard"
          " rate) vs tarif khusus bandara (JFK/Newark)."
      )

      df_rate = (
          df_filtered.groupby("jenis_tarif", as_index=False)
          .agg(
              total_trip=("total_trip", "sum"),
              avg_tarif=("avg_tarif", "mean"),
          )
          .sort_values("total_trip", ascending=True)
      )

      fig_rate = px.bar(
          df_rate,
          x="total_trip",
          y="jenis_tarif",
          orientation="h",
          text_auto=".2s",
          custom_data=["avg_tarif"],
          color_discrete_sequence=["#F7B731"],
      )
      fig_rate.update_traces(
          textposition="outside",
          cliponaxis=False,
          hovertemplate=(
              "<b>%{y}</b><br>"
              "Total Perjalanan: %{x:,.0f}<br>"
              "Rata-rata Tarif: $%{customdata[0]:.2f}<extra></extra>"
          ),
      )
      fig_rate = rapikan_grafik(
          fig_rate, tinggi=360, tampilkan_legenda=False, horizontal=True
      )
      fig_rate.update_layout(margin=dict(l=15, r=45, t=15, b=15))
      fig_rate.update_xaxes(title_text="Total Perjalanan")
      fig_rate.update_yaxes(title_text="")
      st.plotly_chart(fig_rate, use_container_width=True)

  # ============================================================================
  # TABEL DETAIL DATA & EKSPOR CSV (PER JAM, METODE BAYAR & JENIS TARIF)
  # ============================================================================
  with st.expander("📋 Lihat Rincian Data & Unduh CSV"):
    df_tabel_jam = (
        df_filtered.groupby(
            ["jam", "metode_bayar", "jenis_tarif"], as_index=False
        )
        .agg(
            total_trip=("total_trip", "sum"),
            total_pendapatan=("total_pendapatan", "sum"),
            avg_tarif=("avg_tarif", "mean"),
            avg_durasi=("avg_durasi", "mean"),
        )
        .sort_values(["jam", "total_trip"], ascending=[True, False])
    )
    df_tabel_jam["jam"] = df_tabel_jam["jam"].apply(lambda x: f"{x:02d}:00")
    df_tabel_jam["avg_tarif"] = df_tabel_jam["avg_tarif"].round(2)
    df_tabel_jam["avg_durasi"] = df_tabel_jam["avg_durasi"].round(2)

    st.dataframe(df_tabel_jam, use_container_width=True, hide_index=True)