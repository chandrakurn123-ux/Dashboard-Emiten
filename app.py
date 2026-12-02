import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import statsmodels.api as sm
import yfinance as yf
from plotly.subplots import make_subplots
from statsmodels.tsa.api import VAR
from statsmodels.tsa.stattools import adfuller

st.set_page_config(page_title="Equity–Commodity Cockpit", page_icon="📈", layout="wide")
NAVY, BLUE, SKY, RED = "#0b4f8f", "#1f6fb5", "#b9cde3", "#d64550"
PAL = [NAVY, "#d98e04", "#2a9d8f", "#9b5de5"]

st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@300;400;600;700&display=swap');
html, body, .stApp, p, label, span, div {{font-family:'Source Sans 3',sans-serif;}}
.stApp {{background:linear-gradient(135deg,#f6f8fb,#c6d5e5);}}
.stApp {{color:#1c2b3a;}}
.stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp td, .stApp th, .stApp strong {{color:#1c2b3a;}}
.stApp button p, .stApp button span, [data-testid=stAlert] p {{color:inherit !important;}}
[data-testid=stCaptionContainer], [data-testid=stCaptionContainer] * {{color:#4a5b6c !important;}}
table.dk td, table.dk th {{color:#eee;white-space:nowrap;}}
.tilerow {{display:flex;gap:8px;flex-wrap:wrap;}}
.tilerow .tile {{flex:1 1 90px;min-width:0;overflow-wrap:anywhere;}}
[data-testid=stSidebar] .stButton button {{width:100%;height:auto;min-height:2.5rem;padding:.35rem .5rem;}}
[data-testid=stSidebar] .stButton button p {{white-space:normal;overflow:visible;text-overflow:clip;line-height:1.2;}}
[data-baseweb="tag"] {{max-width:100% !important;height:auto !important;}}
[data-baseweb="tag"] span {{max-width:none !important;white-space:normal !important;overflow:visible !important;text-overflow:clip !important;}}
[data-testid=stSidebar] {{background:#fff;border-right:1px solid #1c2b3a55;}}
.block-container {{padding-top:4.2rem;max-width:1400px;}}
div[data-testid="stVerticalBlockBorderWrapper"] {{background:#ffffffd9;border:1px solid #1c2b3a;border-radius:10px;}}
.card {{background:#fff;border:1px solid #1c2b3a;border-radius:10px;padding:16px 18px;margin-bottom:14px;}}
.card.navy {{background:{NAVY};color:#fff;border-color:{NAVY};}}
.card.navy * {{color:#fff;}}
.pill {{display:inline-block;padding:5px 14px;border-radius:999px;background:{NAVY};color:#fff;font-weight:600;font-size:.82rem;margin:0 8px 6px 0;}}
.pill.out {{background:#fff;color:{NAVY};border:1px solid {NAVY};}}
.big {{font-size:2.5rem;font-weight:300;line-height:1.1;color:#1c2b3a;}}
.lbl {{font-size:.75rem;color:#5b6b7b;}}
.tile {{background:#ffffff22;border:1px solid #ffffff44;border-radius:8px;padding:8px 12px;}}
table.dk {{width:100%;border-collapse:collapse;background:#1d1d1f;color:#eee;font-size:.82rem;}}
table.dk th,table.dk td {{padding:7px 10px;text-align:right;border-bottom:1px solid #333;}}
table.dk th:first-child,table.dk td:first-child {{text-align:left;}}
div[role=radiogroup] {{gap:4px;background:#fff;padding:6px;border-radius:999px;display:inline-flex;flex-wrap:wrap;}}
div[role=radiogroup] label {{padding:3px 14px;border-radius:999px;}}
div[role=radiogroup] label > div:first-child {{display:none;}}
div[role=radiogroup] label:has(input:checked) {{background:{NAVY};}}
div[role=radiogroup] label:has(input:checked) p {{color:#fff;}}
</style>""", unsafe_allow_html=True)

COMMODITIES = {
    "Batu bara Newcastle": (["MTF=F"], "USD", "USD/ton"),
    "Minyak WTI": (["CL=F"], "USD", "USD/bbl"),
    "Minyak Brent": (["BZ=F"], "USD", "USD/bbl"),
    "Gas alam": (["NG=F"], "USD", "USD/MMBtu"),
    "Bensin (RBOB)": (["RB=F"], "USD", "USD/gal"),
    "Emas": (["GC=F"], "USD", "USD/oz"),
    "Perak": (["SI=F"], "USD", "USD/oz"),
    "Platinum": (["PL=F"], "USD", "USD/oz"),
    "Tembaga": (["HG=F"], "USD", "USD/lb"),
    "Nikel": (["NI=F", "JJN"], "USD", "USD"),
    "Aluminium": (["ALI=F"], "USD", "USD/ton"),
    "CPO (minyak sawit)": (["FCPO=F", "PO=F"], "MYR", "MYR/ton"),
    "Gula": (["SB=F"], "USD", "USc/lb"),
    "Kopi": (["KC=F"], "USD", "USc/lb"),
    "Kakao": (["CC=F"], "USD", "USD/ton"),
    "Gandum": (["ZW=F"], "USD", "USc/bu"),
    "Jagung": (["ZC=F"], "USD", "USc/bu"),
    "Kedelai": (["ZS=F"], "USD", "USc/bu"),
    "Minyak kedelai": (["ZL=F"], "USD", "USc/lb"),
    "Beras": (["ZR=F"], "USD", "USD/cwt"),
    "Kapas": (["CT=F"], "USD", "USc/lb"),
    "Susu (Kelas III)": (["DC=F"], "USD", "USD/cwt"),
    "Daging sapi (live cattle)": (["LE=F"], "USD", "USc/lb"),
    "Daging babi (lean hogs)": (["HE=F"], "USD", "USc/lb"),
    "Jus jeruk": (["OJ=F"], "USD", "USc/lb"),
}
GROUPS = {
    "Energi": ["Batu bara Newcastle", "Minyak WTI", "Minyak Brent", "Gas alam", "Bensin (RBOB)"],
    "Logam": ["Emas", "Perak", "Platinum", "Tembaga", "Nikel", "Aluminium"],
    "Pangan & consumer": ["CPO (minyak sawit)", "Gula", "Kopi", "Kakao", "Gandum", "Jagung", "Kedelai", "Minyak kedelai",
                          "Beras", "Kapas", "Susu (Kelas III)", "Daging sapi (live cattle)", "Daging babi (lean hogs)", "Jus jeruk"],
}
GRP = {n: g for g, ns in GROUPS.items() for n in ns}
OPTIONS = [n for ns in GROUPS.values() for n in ns]
EMITEN = {
    "ADRO.JK": ["Batu bara Newcastle"], "PTBA.JK": ["Batu bara Newcastle"],
    "ITMG.JK": ["Batu bara Newcastle"], "BUMI.JK": ["Batu bara Newcastle"],
    "ANTM.JK": ["Emas", "Nikel"], "INCO.JK": ["Nikel"],
    "MDKA.JK": ["Emas", "Tembaga"], "AMMN.JK": ["Tembaga", "Emas"],
    "MEDC.JK": ["Minyak Brent", "Gas alam"], "PGAS.JK": ["Gas alam"],
    "AALI.JK": ["CPO (minyak sawit)"], "LSIP.JK": ["CPO (minyak sawit)"],
    "SMAR.JK": ["CPO (minyak sawit)", "Minyak kedelai"], "DSNG.JK": ["CPO (minyak sawit)"],
    "ICBP.JK": ["Gandum"], "INDF.JK": ["Gandum", "CPO (minyak sawit)"],
    "MYOR.JK": ["Gandum", "Gula", "Kopi", "Kakao"], "TBLA.JK": ["Gula", "CPO (minyak sawit)"],
    "ULTJ.JK": ["Susu (Kelas III)", "Gula"], "CMRY.JK": ["Susu (Kelas III)", "Kakao"],
    "CPIN.JK": ["Jagung", "Kedelai"], "JPFA.JK": ["Jagung", "Kedelai"],
}
VARS = ["komoditas", "idr", "ihsg", "saham"]
LAB = {"komoditas": "Komoditas", "idr": "USD/IDR", "ihsg": "IHSG", "saham": "Saham"}


@st.cache_data(ttl=900, show_spinner=False)
def load(tickers: tuple, period: str = "10y"):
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


@st.cache_data(ttl=900, show_spinner="Mengestimasi OLS-HAC, VAR, IRF…")
def fit(R: pd.DataFrame, sk: float, sf: float, last_px: float):
    h = 12
    cols = list(R.columns)
    si, fi = cols.index("saham"), cols.index("idr")
    ki = cols.index("komoditas") if "komoditas" in cols else None
    ols = sm.OLS(R["saham"], sm.add_constant(R[[c for c in cols if c != "saham"]])).fit(cov_type="HAC", cov_kwds={"maxlags": 4})
    reg = pd.DataFrame({"Koef": ols.params, "HAC SE": ols.bse, "t-Stat": ols.tvalues, "p-Val": ols.pvalues})
    reg.index.name = "Param"
    res = VAR(R).fit(2)
    irf = res.irf(h)
    oi = irf.orth_irfs
    lo, hi = irf.errband_mc(orth=True, repl=200, signif=0.1, seed=1)
    point, flo, fhi = res.forecast_interval(R.values[-res.k_ar:], h, alpha=0.1)
    ek = oi[:h, si, ki] / oi[0, ki, ki] * np.log1p(sk / 100) if ki is not None else np.zeros(h)   # dampak shock komoditas
    ef = oi[:h, si, fi] / oi[0, fi, fi] * np.log1p(sf / 100)   # dampak shock USD/IDR
    base = np.cumsum(point[:, si])
    px = lambda c: last_px * np.exp(c)
    adf = []
    for v in cols:
        lv, d = R[v].cumsum(), R[v]
        a, b = adfuller(lv, autolag="AIC"), adfuller(d, autolag="AIC")
        order = "I(0) Stationary" if a[1] < .05 else ("I(1) Diff-Stationary" if b[1] < .05 else "Non-stationary")
        adf.append([LAB[v], a[0], a[1], b[0], b[1], order])
    adf = pd.DataFrame(adf, columns=["variabel", "level_adf", "level_p", "diff_adf", "diff_p", "integrasi"]).set_index("variabel")
    return dict(reg=reg, r2=ols.rsquared, n=int(ols.nobs), oi=oi, lo=lo, hi=hi, fevd=res.fevd(h).decomp,
                maxroot=float(1 / np.abs(res.roots).min()), adf=adf,
                base=px(base), scen=px(base + np.cumsum(ek + ef)), lo_p=px(np.cumsum(flo[:, si])), hi_p=px(np.cumsum(fhi[:, si])),
                imp_k=100 * np.cumsum(ek)[-1], imp_f=100 * np.cumsum(ef)[-1])


def dk(df):
    head = "".join(f"<th>{c}</th>" for c in [df.index.name or "", *df.columns])
    rows = "".join("<tr><td>" + str(i) + "</td>" + "".join(
        f"<td>{v:,.4f}</td>" if isinstance(v, (float, np.floating)) else f"<td>{v}</td>" for v in r) + "</tr>"
        for i, r in zip(df.index, df.itertuples(index=False)))
    st.markdown(f"<div style='overflow-x:auto'><table class='dk'><tr>{head}</tr>{rows}</table></div>", unsafe_allow_html=True)


LAY = dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=10, r=10, t=44, b=36),
           template="plotly_white", font=dict(family="Source Sans 3", color="#1c2b3a"), legend=dict(orientation="h", y=-0.15))

def show(fig):
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    fig.update_layout(title_x=0.02, title_xanchor="left", title_font_size=15)
    st.plotly_chart(fig, theme=None)


# ---------------- Sidebar ----------------
sb = st.sidebar
sb.markdown(f"<div style='color:{NAVY};font-weight:700;font-size:1.3rem'>Kalibrasi Skenario</div>", unsafe_allow_html=True)
pilihan = sb.selectbox("Emiten", list(EMITEN) + ["Lainnya…"])
if pilihan == "Lainnya…":
    ticker, default = sb.text_input("Kode saham (mis. BBCA.JK)", "BBCA.JK").strip().upper(), []
else:
    ticker, default = pilihan, EMITEN[pilihan]
chosen = sb.multiselect("Komoditas terkait (opsional)", OPTIONS, default=default, key=f"komoditas_{ticker}",
                        format_func=lambda n: f"{GRP[n]} · {n}",
                        help="Kosongkan untuk mode tanpa komoditas: model memakai USD/IDR dan IHSG saja.")
st.session_state.setdefault("k_shock", 10)
st.session_state.setdefault("fx_shock", 0)
k_shock = sb.slider("Shock harga komoditas (%)", -30, 30, key="k_shock", disabled=not chosen)
fx_shock = sb.slider("Shock depresiasi USD/IDR (%)", -10, 10, key="fx_shock")


def preset(k, f):
    st.session_state.update(k_shock=k, fx_shock=f)


sb.caption("Preset cepat")
c1, c2 = sb.columns(2)
c1.button("Baseline", on_click=preset, args=(0, 0))
c2.button("Komod. +10%", on_click=preset, args=(10, 0))
c1.button("Komod. −10%", on_click=preset, args=(-10, 0))
c2.button("IDR +5%", on_click=preset, args=(0, 5))
if sb.button("Perbarui data"):
    st.cache_data.clear()

# ---------------- Data ----------------
_, stock = load((ticker,))
_, mk = load(("^JKSE",))
_, fx = load(("USDIDR=X",))
if stock.empty or mk.empty or fx.empty:
    st.error(f"Data {ticker}, IHSG, atau USD/IDR tidak tersedia. Cek kode saham (BEI memakai akhiran .JK).")
    st.stop()
comm = {}
for n in chosen:
    cands, ccy, unit = COMMODITIES[n]
    t, df = load(tuple(cands))
    if df.empty:
        st.warning(f"Data {n} tidak tersedia di Yahoo Finance (dicoba: {', '.join(cands)}).")
    else:
        comm[n] = (t, df["Close"], unit)
if chosen and not comm:
    st.warning("Tidak ada data komoditas yang bisa dimuat; dashboard ditampilkan tanpa komoditas.")

HAS = bool(comm)
VARS = (["komoditas"] if HAS else []) + ["idr", "ihsg", "saham"]
FAC = "komoditas" if HAS else "ihsg"   # faktor utama untuk beta
k_eff = int(k_shock) if HAS else 0
lr = lambda s: np.log(s.resample("ME").last()).diff()
parts = {"idr": lr(fx["Close"]), "ihsg": lr(mk["Close"]), "saham": lr(stock["Close"])}
if HAS:
    parts = {"komoditas": pd.concat([lr(s) for _, s, _ in comm.values()], axis=1).mean(axis=1), **parts}
R = pd.concat(parts, axis=1).dropna()[VARS]
if len(R) < 48:
    st.error(f"Data bulanan bersama hanya {len(R)} observasi (butuh minimal 48). Coba emiten/komoditas lain.")
    st.stop()

last_px = float(stock["Close"].iloc[-1])
M = fit(R, float(k_eff), float(fx_shock), last_px)
beta, pbeta = M["reg"].loc[FAC, "Koef"], M["reg"].loc[FAC, "p-Val"]
d12 = (M["scen"][-1] / M["base"][-1] - 1) * 100
stance = "Positif" if d12 > 3 else ("Negatif" if d12 < -3 else "Netral")

# ---------------- Header ----------------
ctxt = f"Komoditas: {', '.join(comm)}" if comm else "Tanpa komoditas"
hl, hr = st.columns([3, 1.4])
with hl:
    st.markdown(f"<h1 style='margin:0;color:#1c2b3a'>{ticker} Equity–Commodity Cockpit</h1>"
                f"<div class='lbl' style='margin-bottom:10px'>Transmisi harga komoditas dan kurs ke saham · OLS-HAC, SVAR, FEVD · {R.index[0]:%b %Y}–{R.index[-1]:%b %Y}</div>"
                f"<span class='pill'>Harga Rp {last_px:,.0f}</span><span class='pill'>Skenario 12M Rp {M['scen'][-1]:,.0f}</span>"
                f"<span class='pill out'>{ctxt}</span><span class='pill out'>Stance: {stance}</span>",
                unsafe_allow_html=True)
with hr:
    k1, k2, k3 = st.columns(3)
    for col, v, l in ((k1, f"{M['n']}", "Obs bulanan"), (k2, f"{M['r2']*100:.1f}%", "R² OLS"), (k3, f"{beta:.2f}", "Beta " + LAB[FAC].lower())):
        col.markdown(f"<div class='big' style='text-align:right'>{v}</div><div class='lbl' style='text-align:right'>{l}</div>", unsafe_allow_html=True)

page = st.radio("nav", ["Overview", "Harga", "Regresi HAC", "Transmisi VAR", "FEVD & Forecast", "Policy Memo"],
                horizontal=True, label_visibility="collapsed")

# ---------------- Overview ----------------
if page == "Overview":
    a, b, c = st.columns([1.1, 1, 1])
    with a:
        ctile = (f"<div class='tile'>{list(comm)[0]}<br><b>{next(iter(comm.values()))[1].iloc[-1]:,.2f}</b></div>" if comm else "")
        st.markdown(f"""<div class='card navy'><b>Snapshot Skenario</b><div class='lbl' style='color:#cfe0f2'>Horizon 12 bulan</div>
        <div class='big' style='color:#fff;font-size:2.8rem'>Rp {M['scen'][-1]:,.0f}</div>
        <div class='tile' style='margin:8px 0'>vs baseline Rp {M['base'][-1]:,.0f} ({d12:+.1f}%)</div>
        <div class='tilerow'>{ctile}
        <div class='tile'>USD/IDR<br><b>{fx['Close'].iloc[-1]:,.0f}</b></div>
        <div class='tile'>IHSG<br><b>{mk['Close'].iloc[-1]:,.0f}</b></div></div></div>""", unsafe_allow_html=True)
    with b, st.container(border=True):
        fig = go.Figure(go.Bar(x=["Komoditas", "USD/IDR", "Total"], y=[M["imp_k"], M["imp_f"], M["imp_k"] + M["imp_f"]],
                               marker_color=[SKY, SKY, NAVY], text=[f"{v:+.2f}" for v in (M["imp_k"], M["imp_f"], M["imp_k"] + M["imp_f"])]))
        fig.update_layout(**LAY, height=250, title=f"Dampak 12M ke {ticker} (pp)")
        show(fig)
    with c, st.container(border=True):
        fig = go.Figure(go.Indicator(mode="gauge+number", value=beta, number=dict(valueformat=".2f", font=dict(size=38)),
                                     title=dict(text=f"Beta thd {LAB[FAC].lower()}", font=dict(size=14)),
                                     gauge=dict(axis=dict(range=[-1, 2]), bar=dict(color=NAVY),
                                                steps=[dict(range=[-1, 0], color="#f0d4d6"), dict(range=[0, 2], color=SKY)])))
        fig.update_layout(**LAY, height=250)
        fig.update_layout(margin=dict(l=30, r=30, t=60, b=10))
        show(fig)
    with st.container(border=True):
        x = ["Now"] + [f"M+{i}" for i in range(1, 13)]
        j = lambda v: [last_px, *v]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=x, y=j(M["hi_p"]), line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=x, y=j(M["lo_p"]), fill="tonexty", fillcolor="rgba(185,205,227,.55)", line=dict(width=0), name="CI 90%"))
        fig.add_trace(go.Scatter(x=x, y=j(M["base"]), name="Baseline VAR", line=dict(color="#7a8aa0", dash="dot")))
        fig.add_trace(go.Scatter(x=x, y=j(M["scen"]), name="Skenario", line=dict(color=NAVY, width=3)))
        fig.update_layout(**LAY, height=340, title=f"Jalur harga {ticker} bersyarat (Rp)")
        show(fig)
    sig = "signifikan" if pbeta < .05 else "tidak signifikan"
    p_fx = M["reg"].loc["idr", "p-Val"]
    st.markdown(f"""<div class='card navy'><b>Brief & Checklist</b><ul style='margin:8px 0 0 0'>
    <li>Beta {LAB[FAC].lower()} {beta:.2f} ({sig}, p={pbeta:.3f}); R² {M['r2']*100:.1f}%.</li>
    <li>Eksposur kurs USD/IDR {M['reg'].loc['idr','Koef']:.2f} ({'signifikan' if p_fx < .05 else 'tidak signifikan'}).</li>
    <li>Skenario komoditas {k_eff:+d}% dan IDR {fx_shock:+d}% menggeser harga 12M {d12:+.1f}% terhadap baseline → {stance}.</li>
    <li>Stabilitas VAR: akar invers maks {M['maxroot']:.3f} ({'stabil' if M['maxroot'] < 1 else 'TIDAK stabil'}).</li></ul></div>""", unsafe_allow_html=True)

# ---------------- Harga ----------------
elif page == "Harga":
    s1 = stock.loc[stock.index[-1] - pd.DateOffset(years=1):]
    with st.container(border=True):
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[.75, .25], vertical_spacing=.03)
        fig.add_trace(go.Candlestick(x=s1.index, open=s1["Open"], high=s1["High"], low=s1["Low"], close=s1["Close"], name=ticker), row=1, col=1)
        for w, c in ((20, "#2a9d8f"), (50, "#9b5de5")):
            fig.add_trace(go.Scatter(x=s1.index, y=stock["Close"].rolling(w).mean().loc[s1.index], name=f"MA{w}", line=dict(width=1.3, color=c)), row=1, col=1)
        fig.add_trace(go.Bar(x=s1.index, y=s1["Volume"], name="Volume", marker_color="#9aa5b1"), row=2, col=1)
        fig.update_layout(**LAY, height=520, xaxis_rangeslider_visible=False)
        show(fig)
    with st.container(border=True):
        base = pd.concat([stock["Close"].rename(ticker)] + [s.rename(n) for n, (_, s, _) in comm.items()], axis=1).ffill().dropna().loc[s1.index[0]:]
        base = base / base.iloc[0] * 100
        fig = go.Figure([go.Scatter(x=base.index, y=base[c], name=c, line=dict(width=3 if c == ticker else 1.6, color=PAL[i % 4])) for i, c in enumerate(base.columns)])
        fig.update_layout(**LAY, height=320, title="Kinerja relatif 1 tahun (awal = 100)")
        show(fig)

# ---------------- Regresi ----------------
elif page == "Regresi HAC":
    l, r = st.columns([1.5, 1])
    with l, st.container(border=True):
        rb = (R["saham"].rolling(24).cov(R[FAC]) / R[FAC].rolling(24).var()).dropna()
        fig = go.Figure(go.Scatter(x=rb.index, y=rb, line=dict(color=NAVY, width=2.5), name="Beta 24 bulan"))
        fig.add_hline(y=0, line_dash="dot", line_color="#888")
        fig.update_layout(**LAY, height=330, title=f"Beta bergulir saham thd {LAB[FAC].lower()} (24 bulan)")
        show(fig)
        xk, ys = R[FAC] * 100, R["saham"] * 100
        k, b0 = np.polyfit(xk, ys, 1)
        xs = np.array([xk.min(), xk.max()])
        fig = go.Figure(go.Scatter(x=xk, y=ys, mode="markers", marker=dict(color="#d98e04", opacity=.6)))
        fig.add_trace(go.Scatter(x=xs, y=k * xs + b0, mode="lines", line=dict(color=NAVY)))
        fig.update_layout(**LAY, height=300, showlegend=False, xaxis_title=f"Return bulanan {LAB[FAC].lower()} (%)", yaxis_title=f"Return {ticker} (%)")
        show(fig)
    with r, st.container(border=True):
        st.markdown("**Estimasi Newey-West HAC (maxlags=4)**")
        dk(M["reg"])
        st.markdown(f"<div class='lbl' style='margin-top:10px'>Model: return {ticker} = c + {' + '.join(LAB[v] for v in VARS[:-1])}. "
                    f"R² {M['r2']:.3f}, {M['n']} observasi bulanan. Komoditas = rata-rata log-return komoditas terpilih.</div>", unsafe_allow_html=True)

# ---------------- VAR / IRF ----------------
elif page == "Transmisi VAR":
    imp = st.selectbox("Impuls (shock 1 s.d.)", VARS, format_func=LAB.get)
    i = VARS.index(imp)
    fig = make_subplots(rows=2, cols=2, subplot_titles=[f"Respons: {LAB[v]} (%)" for v in VARS])
    for k, v in enumerate(VARS):
        rr, cc = k // 2 + 1, k % 2 + 1
        t = list(range(13))
        fig.add_trace(go.Scatter(x=t, y=100 * M["hi"][:, k, i], line=dict(width=0), showlegend=False), row=rr, col=cc)
        fig.add_trace(go.Scatter(x=t, y=100 * M["lo"][:, k, i], fill="tonexty", fillcolor="rgba(185,205,227,.6)", line=dict(width=0), showlegend=False), row=rr, col=cc)
        fig.add_trace(go.Scatter(x=t, y=100 * M["oi"][:, k, i], line=dict(color=NAVY, width=2.5), showlegend=False), row=rr, col=cc)
    fig.update_layout(**LAY, height=560)
    with st.container(border=True):
        show(fig)
    st.caption(f"IRF ortogonal (Cholesky: {' → '.join(LAB[v] for v in VARS)}), VAR(2), band 90% Monte Carlo. Akar invers maks {M['maxroot']:.3f}.")

# ---------------- FEVD & ADF ----------------
elif page == "FEVD & Forecast":
    l, r = st.columns([1.2, 1])
    with l, st.container(border=True):
        d = M["fevd"][len(VARS) - 1] * 100
        fig = go.Figure([go.Bar(x=list(range(1, 13)), y=d[:, k], name=LAB[v], marker_color=PAL[k]) for k, v in enumerate(VARS)])
        fig.update_layout(**LAY, barmode="stack", height=380, title=f"FEVD return {ticker} (% varians)", xaxis_title="Bulan")
        show(fig)
    with r, st.container(border=True):
        st.markdown("**Ringkasan skenario 12M**")
        dk(pd.DataFrame({"Awal": [last_px], "Baseline 12M": [M["base"][-1]], "Skenario 12M": [M["scen"][-1]],
                         "Delta (%)": [d12]}, index=pd.Index([f"Harga {ticker} (Rp)"], name="Variabel")))
    with st.container(border=True):
        st.markdown("**Uji stasioneritas Augmented Dickey-Fuller**")
        dk(M["adf"])

# ---------------- Memo ----------------
else:
    memo = f"""# Memo Kuantitatif {ticker} — Transmisi Komoditas & Kurs

**Tanggal data:** {R.index[-1]:%Y-%m-%d} | **Horizon:** 12 bulan | **Sampel:** {M['n']} observasi bulanan

## 1. Asumsi skenario
- Shock harga komoditas ({', '.join(comm) or 'tanpa komoditas'}): **{k_eff:+d}%**
- Shock depresiasi USD/IDR: **{fx_shock:+d}%**

## 2. Hasil
| Indikator | Nilai |
|---|---|
| Harga terakhir | Rp {last_px:,.0f} |
| Baseline 12M (VAR) | Rp {M['base'][-1]:,.0f} |
| Skenario 12M | Rp {M['scen'][-1]:,.0f} |
| Selisih skenario vs baseline | {d12:+.1f}% |
| Dampak komoditas / kurs (pp) | {M['imp_k']:+.2f} / {M['imp_f']:+.2f} |

## 3. Diagnostik
- Beta {LAB[FAC].lower()} {beta:.2f} (p={pbeta:.3f}), R² {M['r2']:.3f} (OLS, Newey-West HAC).
- VAR(2) {'stabil' if M['maxroot'] < 1 else 'tidak stabil'}, akar invers maks {M['maxroot']:.3f}.

## 4. Kesimpulan
Stance skenario: **{stance}**. Hasil bersifat statistik historis, bukan rekomendasi investasi.
"""
    with st.container(border=True):
        st.markdown(memo)
    st.download_button("Unduh Memo (.md)", memo.encode(), file_name=f"{ticker}_memo.md", mime="text/markdown")

st.caption("Sumber: Yahoo Finance via yfinance (harian, dapat tertunda), diagregasi bulanan. Bukan rekomendasi investasi.")
