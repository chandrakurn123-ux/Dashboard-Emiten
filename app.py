import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf
from plotly.subplots import make_subplots

st.set_page_config(page_title="Emiten & Komoditas", page_icon="📈", layout="wide")

STOCK_C, COMM_C = "#1f4e79", "#d98e04"
PALETTE = ["#d98e04", "#2a9d8f", "#9b5de5", "#c1121f"]

# nama -> (kandidat ticker Yahoo Finance, mata uang, satuan)
# Kandidat dicoba berurutan; yang pertama punya data dipakai.
COMMODITIES = {
    "Batu bara Newcastle": (["MTF=F"], "USD", "USD/ton"),
    "Emas": (["GC=F"], "USD", "USD/oz"),
    "Perak": (["SI=F"], "USD", "USD/oz"),
    "Tembaga": (["HG=F"], "USD", "USD/lb"),
    "Nikel": (["NI=F", "JJN"], "USD", "USD"),
    "Minyak WTI": (["CL=F"], "USD", "USD/bbl"),
    "Minyak Brent": (["BZ=F"], "USD", "USD/bbl"),
    "Gas alam": (["NG=F"], "USD", "USD/MMBtu"),
    "CPO (minyak sawit)": (["FCPO=F", "PO=F"], "MYR", "MYR/ton"),
}

# emiten -> komoditas terkait (otomatis terpilih). Tambah/ubah sesuai kebutuhan.
EMITEN = {
    "ADRO.JK": ["Batu bara Newcastle"],
    "PTBA.JK": ["Batu bara Newcastle"],
    "ITMG.JK": ["Batu bara Newcastle"],
    "BUMI.JK": ["Batu bara Newcastle"],
    "ANTM.JK": ["Emas", "Nikel"],
    "INCO.JK": ["Nikel"],
    "MDKA.JK": ["Emas", "Tembaga"],
    "AMMN.JK": ["Tembaga", "Emas"],
    "MEDC.JK": ["Minyak Brent", "Gas alam"],
    "PGAS.JK": ["Gas alam"],
    "AALI.JK": ["CPO (minyak sawit)"],
    "LSIP.JK": ["CPO (minyak sawit)"],
}


@st.cache_data(ttl=300, show_spinner=False)
def load(tickers: tuple, period: str):
    for t in tickers:
        try:
            df = yf.download(t, period=period, interval="1d", auto_adjust=True, progress=False)
        except Exception:
            continue
        if df is None or df.empty:
            continue
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.loc[:, ~df.columns.duplicated()].dropna(subset=["Close"])
        df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
        return t, df
    return None, pd.DataFrame()


# ---------- Sidebar ----------
sb = st.sidebar
sb.header("Pengaturan")
pilihan = sb.selectbox("Emiten", list(EMITEN) + ["Lainnya…"])
if pilihan == "Lainnya…":
    ticker = sb.text_input("Kode saham (format Yahoo, mis. BBCA.JK)", "BBCA.JK").strip().upper()
    default = []
else:
    ticker, default = pilihan, EMITEN[pilihan]
chosen = sb.multiselect("Komoditas terkait", list(COMMODITIES), default=default, key=f"komoditas_{ticker}")
period_label = sb.selectbox("Periode", ["3 bulan", "6 bulan", "1 tahun", "2 tahun", "5 tahun"], index=2)
period = {"3 bulan": "3mo", "6 bulan": "6mo", "1 tahun": "1y", "2 tahun": "2y", "5 tahun": "5y"}[period_label]
to_idr = sb.toggle("Komoditas dalam Rupiah", value=False)
ma1 = sb.number_input("MA cepat (hari)", 5, 100, 20)
ma2 = sb.number_input("MA lambat (hari)", 10, 250, 50)
win = sb.slider("Jendela korelasi bergulir (hari)", 10, 120, 30)
lag = sb.slider("Lag komoditas (hari)", 0, 10, 0, help="Geser pergerakan komoditas untuk menguji apakah ia mendahului saham.")
if sb.button("Perbarui data"):
    st.cache_data.clear()

# ---------- Data ----------
_, stock = load((ticker,), period)
if stock.empty:
    st.error(f"Data untuk {ticker} tidak ditemukan. Cek kode saham (saham BEI memakai akhiran .JK).")
    st.stop()

comm = {}  # nama -> (ticker dipakai, seri harga, mata uang, satuan)
for name in chosen:
    cands, ccy, unit = COMMODITIES[name]
    t, df = load(tuple(cands), period)
    if df.empty:
        st.warning(f"Data {name} tidak tersedia di Yahoo Finance (dicoba: {', '.join(cands)}).")
    else:
        comm[name] = (t, df["Close"], ccy, unit)

if to_idr and comm:
    _, fx = load(("USDIDR=X",), period)
    if fx.empty:
        st.warning("Kurs USD/IDR tidak tersedia, komoditas tetap dalam mata uang asli.")
    else:
        for n, (t, s, ccy, unit) in list(comm.items()):
            if ccy == "USD":
                rate = fx["Close"].reindex(s.index, method="ffill").bfill()
                comm[n] = (t, s * rate, "IDR", unit.replace("USD", "Rp"))

close = stock["Close"]


def chg(s, n=1):
    return (s.iloc[-1] / s.iloc[-1 - n] - 1) * 100 if len(s) > n else np.nan


def returns(n):
    df = pd.concat([close.rename("saham"), comm[n][1].rename("komoditas")], axis=1).dropna()
    r = df.pct_change()
    r["komoditas"] = r["komoditas"].shift(lag)
    return r.dropna()


# ---------- Header & KPI ----------
st.title(ticker)
cols = st.columns(1 + len(comm))
cols[0].metric("Harga terakhir", f"Rp {close.iloc[-1]:,.0f}", f"{chg(close):+.2f}% hari ini")
for col, (n, (t, s, ccy, unit)) in zip(cols[1:], comm.items()):
    col.metric(n, f"{s.iloc[-1]:,.2f}", f"{chg(s):+.2f}% · {unit}")

tab1, tab2, tab3, tab4 = st.tabs(["Harga saham", "Saham vs komoditas", "Korelasi", "Data"])

# ---------- Tab 1: candlestick ----------
with tab1:
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.75, 0.25], vertical_spacing=0.03)
    fig.add_trace(go.Candlestick(x=stock.index, open=stock["Open"], high=stock["High"],
                                 low=stock["Low"], close=close, name=ticker), row=1, col=1)
    for w, c in ((ma1, "#2a9d8f"), (ma2, "#9b5de5")):
        fig.add_trace(go.Scatter(x=stock.index, y=close.rolling(int(w)).mean(), name=f"MA{int(w)}",
                                 line=dict(width=1.3, color=c)), row=1, col=1)
    fig.add_trace(go.Bar(x=stock.index, y=stock["Volume"], name="Volume", marker_color="#9aa5b1"), row=2, col=1)
    fig.update_layout(height=540, xaxis_rangeslider_visible=False, margin=dict(l=0, r=0, t=10, b=0),
                      legend=dict(orientation="h", y=1.04))
    st.plotly_chart(fig)

# ---------- Tab 2: saham vs komoditas (dua sumbu) ----------
with tab2:
    if not comm:
        st.info("Pilih minimal satu komoditas di sidebar.")
    for n, (t, s, ccy, unit) in comm.items():
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Scatter(x=s.index, y=s, name=f"{n} ({t})", line=dict(color=COMM_C, width=2)), secondary_y=False)
        fig.add_trace(go.Scatter(x=close.index, y=close, name=ticker, line=dict(color=STOCK_C, width=2)), secondary_y=True)
        fig.update_yaxes(title_text=unit, secondary_y=False)
        fig.update_yaxes(title_text="Rp / saham", secondary_y=True, showgrid=False)
        fig.update_layout(height=340, margin=dict(l=0, r=0, t=30, b=0), title=n, legend=dict(orientation="h", y=-0.15))
        st.plotly_chart(fig)

# ---------- Tab 3: korelasi ----------
with tab3:
    if not comm:
        st.info("Pilih minimal satu komoditas di sidebar.")
    else:
        base = pd.concat([close.rename(ticker)] + [s.rename(n) for n, (_, s, _, _) in comm.items()], axis=1)
        base = base.ffill().dropna()
        base = base / base.iloc[0] * 100
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=base.index, y=base[ticker], name=ticker, line=dict(color=STOCK_C, width=3)))
        for i, n in enumerate(comm):
            fig.add_trace(go.Scatter(x=base.index, y=base[n], name=n, line=dict(color=PALETTE[i % 4], width=1.8)))
        fig.update_layout(height=360, title="Kinerja relatif (awal periode = 100)", margin=dict(l=0, r=0, t=40, b=0),
                          legend=dict(orientation="h", y=-0.15))
        st.plotly_chart(fig)

        R = {n: returns(n) for n in comm}
        rows = []
        for n, r in R.items():
            if len(r) > 10:
                rows.append({"Komoditas": n, "Korelasi return harian": r.corr().iloc[0, 1],
                             "Beta saham thd komoditas": r.cov().iloc[0, 1] / r["komoditas"].var(),
                             "Observasi (hari)": len(r)})
        if rows:
            st.dataframe(pd.DataFrame(rows).style.format({"Korelasi return harian": "{:.2f}",
                                                          "Beta saham thd komoditas": "{:.2f}"}), hide_index=True)

        fig = go.Figure()
        for i, (n, r) in enumerate(R.items()):
            roll = r["saham"].rolling(win).corr(r["komoditas"])
            fig.add_trace(go.Scatter(x=roll.index, y=roll, name=n, line=dict(color=PALETTE[i % 4])))
        fig.add_hline(y=0, line_dash="dot", line_color="#888")
        fig.update_layout(height=300, title=f"Korelasi bergulir {win} hari", yaxis_range=[-1, 1],
                          margin=dict(l=0, r=0, t=40, b=0), legend=dict(orientation="h", y=-0.2))
        st.plotly_chart(fig)

        pick = st.selectbox("Scatter return harian", list(comm)) if len(comm) > 1 else list(comm)[0]
        r = R[pick] * 100
        if len(r) > 10:
            k, b0 = np.polyfit(r["komoditas"], r["saham"], 1)
            xs = np.array([r["komoditas"].min(), r["komoditas"].max()])
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=r["komoditas"], y=r["saham"], mode="markers", name="Harian",
                                     marker=dict(color=COMM_C, opacity=0.55)))
            fig.add_trace(go.Scatter(x=xs, y=k * xs + b0, mode="lines", name="Garis tren", line=dict(color=STOCK_C)))
            fig.update_layout(height=340, xaxis_title=f"Return {pick} (%)", yaxis_title=f"Return {ticker} (%)",
                              margin=dict(l=0, r=0, t=10, b=0))
            st.plotly_chart(fig)

# ---------- Tab 4: data ----------
with tab4:
    merged = pd.concat([stock[["Open", "High", "Low", "Close", "Volume"]]] +
                       [s.rename(n) for n, (_, s, _, _) in comm.items()], axis=1)
    st.dataframe(merged.sort_index(ascending=False))
    st.download_button("Unduh CSV", merged.to_csv().encode(), file_name=f"{ticker}_komoditas.csv", mime="text/csv")

st.caption("Sumber: Yahoo Finance via yfinance, data harian dan dapat tertunda. Bukan rekomendasi investasi.")
