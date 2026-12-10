"""
Painel da Dimensão Humana do ISH (ano de referência 2025)
Rodar:  streamlit run app.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DADOS = Path(__file__).resolve().parent / "dados"

# ----------------------------------------------------------------------------
# Configuração geral
# ----------------------------------------------------------------------------
st.set_page_config(page_title="ISH 2025 · Dimensão Humana", page_icon="💧", layout="wide")

st.markdown(
    """
    <style>
      html, body, [class*="css"] { font-size: 18px; }
      .block-container { padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1500px; }
      h1 { font-size: 2.2rem !important; font-weight: 700; color: #0f2a3f; margin-bottom: 0 !important; }
      .subtitulo { color: #52606d; font-size: 1.1rem; margin-top: .2rem; margin-bottom: 1.2rem; }
      .kpi { background: #f5f7fa; border-radius: 14px; padding: 16px 20px; border: 1px solid #e4e7eb; }
      .kpi .rotulo { color: #52606d; font-size: .95rem; }
      .kpi .valor { color: #0f2a3f; font-size: 2rem; font-weight: 700; line-height: 1.2; }
      .kpi .nota { color: #7b8794; font-size: .85rem; }
      .ficha { background: #f5f7fa; border-radius: 14px; padding: 14px 18px; border: 1px solid #e4e7eb; margin-bottom: 10px; }
      .ficha b { color: #0f2a3f; }
      .stTabs [data-baseweb="tab"] { font-size: 1.05rem; padding: 10px 18px; }
      section[data-testid="stSidebar"] { background: #f5f7fa; }
      .legenda-item { display: flex; align-items: center; gap: 10px; margin: 4px 0; font-size: .95rem; }
      .legenda-cor { width: 18px; height: 18px; border-radius: 4px; flex: none; }
    </style>
    """,
    unsafe_allow_html=True,
)

# Paleta oficial do ISH (classes 1 a 5, maior = melhor) e "sem dados"
CORES = {1: "#b2182b", 2: "#ef8a62", 3: "#f6e8a6", 4: "#91cf60", 5: "#1a9850"}
COR_SEM = "#d1d5db"
NOMES_CLASSE = {1: "Muito baixa", 2: "Baixa", 3: "Moderada", 4: "Alta", 5: "Muito alta"}

INDICADORES = {
    "H1": {
        "nome": "Cobertura de abastecimento de água",
        "curto": "H1 Cobertura",
        "fonte": "SINISA 2025 (ano-base 2024), IAG0001",
        "formula": "População atendida com água ÷ população residente (IAG0001 ÷ 100).",
        "otto": "Soma da população atendida ÷ soma da residente, distribuídas por fração de área; mínimo de 50% da área com dados.",
        "robustez": "Robusto",
    },
    "H2": {
        "nome": "Saneamento básico",
        "curto": "H2 Saneamento",
        "fonte": "IBGE, Censo Demográfico 2022 (tabelas 7555 e 10152)",
        "formula": "Média de esgoto adequado (rede, pluvial ou fossa séptica) e lixo coletado, em moradores: (E + R) ÷ 2.",
        "otto": "Moradores atendidos ÷ moradores totais, distribuídos por fração de área; mínimo de 50% da área com dados.",
        "robustez": "Moderado",
    },
    "H3": {
        "nome": "Potabilidade da água",
        "curto": "H3 Potabilidade",
        "fonte": "Vigiágua/SISAGUA 2024, vigilância, parâmetros básicos",
        "formula": "Média da conformidade de E. coli, coliformes totais, turbidez e cloro residual; exige os 4 parâmetros com 10 ou mais amostras.",
        "otto": "Média ponderada pela população distribuída por fração de área; mínimo de 50% da área com dados.",
        "robustez": "Moderado",
    },
    "H4": {
        "nome": "Intermitência do abastecimento",
        "curto": "H4 Intermitência",
        "fonte": "SINISA 2025 (ano-base 2024), IAG3007",
        "formula": "1 − IAG3007 ÷ 100 (limitado a 100%). Município que declarou zero paralisações e interrupções recebe H4 = 1.",
        "otto": "Média ponderada pela população distribuída por fração de área; mínimo de 50% da área com dados.",
        "robustez": "Frágil",
    },
}
CODIGOS = list(INDICADORES)


def br(x, casas=2):
    """Número no formato brasileiro."""
    if x is None or (isinstance(x, float) and np.isnan(x)) or pd.isna(x):
        return "–"
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ----------------------------------------------------------------------------
# Dados
# ----------------------------------------------------------------------------
@st.cache_data
def carregar_tabelas():
    mun = pd.read_parquet(DADOS / "humana_municipal.parquet")
    otto = pd.read_parquet(DADOS / "humana_otto_n4.parquet")
    mun["codigo_ibge"] = mun["codigo_ibge"].astype(str)
    otto["wts_pk"] = otto["wts_pk"].astype(str)
    otto["nome"] = "Ottobacia " + otto["wts_pk"]
    return mun, otto


@st.cache_data
def carregar_geo(arquivo, id_col):
    caminho = DADOS / arquivo
    if not caminho.exists():
        return None
    with open(caminho, encoding="utf-8") as f:
        gj = json.load(f)
    for ft in gj["features"]:
        ft["id"] = str(ft["properties"][id_col])
    return gj


mun, otto = carregar_tabelas()
geo_mun = carregar_geo("municipios_leve.geojson", "codigo_ibge")
geo_otto = carregar_geo("otto_n4_leve.geojson", "wts_pk")

# ----------------------------------------------------------------------------
# Barra lateral
# ----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### Escolhas")
    escala = st.radio("Escala", ["Municípios", "Ottobacias N4"], horizontal=True)
    cod = st.selectbox(
        "Indicador", CODIGOS, format_func=lambda c: f"{c} · {INDICADORES[c]['nome']}"
    )
    classificacao = st.radio("Classes do mapa", ["Quintis", "Intervalos iguais (0,2)"], horizontal=False)
    st.markdown("---")
    regioes = sorted(mun["regiao"].dropna().unique())
    sel_reg = st.multiselect("Região", regioes, placeholder="Todas")
    ufs_disp = sorted(mun.loc[mun["regiao"].isin(sel_reg) if sel_reg else slice(None), "uf"].dropna().unique())
    sel_uf = st.multiselect("UF", ufs_disp, placeholder="Todas")
    st.markdown("---")
    st.caption(
        "ISH, ano de referência 2025 · Dimensão Humana. "
        "Valores de 0 a 1, maior é melhor. Ausência de dado não vira zero: aparece em cinza."
    )

eh_mun = escala == "Municípios"
base = mun if eh_mun else otto
id_col = "codigo_ibge" if eh_mun else "wts_pk"
nome_col = "municipio" if eh_mun else "nome"
geo = geo_mun if eh_mun else geo_otto

# filtro territorial
ufs_alvo = sel_uf or (ufs_disp if sel_reg else None)
if ufs_alvo:
    if eh_mun:
        df = base[base["uf"].isin(ufs_alvo)].copy()
    else:
        alvo = set(ufs_alvo)
        df = base[base["ufs"].fillna("").apply(lambda s: bool(alvo & set(s.split(","))))].copy()
else:
    df = base.copy()

col_classe = f"{cod}_quintil" if classificacao == "Quintis" else f"{cod}_classe"
info = INDICADORES[cod]
recorte = ", ".join(sel_uf) if sel_uf else (", ".join(sel_reg) if sel_reg else "Brasil")


def faixas_quintis(tabela, cod):
    """Intervalo de valores de cada quintil (calculado no Brasil todo, como no notebook)."""
    t = tabela.dropna(subset=[cod, f"{cod}_quintil"])
    g = t.groupby(f"{cod}_quintil")[cod].agg(["min", "max"])
    return {int(k): (v["min"], v["max"]) for k, v in g.iterrows()}


def rotulos_classes(tabela, cod, quintis):
    if quintis:
        fx = faixas_quintis(tabela, cod)
        nomes = {1: "Q1 · 20% piores", 2: "Q2", 3: "Q3", 4: "Q4", 5: "Q5 · 20% melhores"}
        return {k: f"{nomes[k]} ({br(fx[k][0])} a {br(fx[k][1])})" for k in fx}
    limites = {1: "0 a 0,2", 2: "0,2 a 0,4", 3: "0,4 a 0,6", 4: "0,6 a 0,8", 5: "0,8 a 1"}
    return {k: f"{NOMES_CLASSE[k]} ({limites[k]})" for k in range(1, 6)}


rotulos = rotulos_classes(base, cod, classificacao == "Quintis")
df["_classe"] = df[col_classe].astype("Int64")
df["_rotulo"] = df["_classe"].map(lambda k: rotulos.get(int(k)) if pd.notna(k) else "Sem dados")

# ----------------------------------------------------------------------------
# Cabeçalho e números-resumo
# ----------------------------------------------------------------------------
st.markdown("# Dimensão Humana do ISH")
st.markdown(
    f"<div class='subtitulo'>Ano de referência 2025 · {escala} · {recorte}</div>", unsafe_allow_html=True
)

vals = df[cod].dropna()
n_total, n_ok = len(df), len(vals)
k1, k2, k3, k4 = st.columns(4)
for col, rotulo, valor, nota in [
    (k1, "Indicador", cod, info["nome"]),
    (k2, "Média", br(vals.mean()), f"mediana {br(vals.median())}"),
    (k3, "Com dados", f"{n_ok:,}".replace(",", "."), f"de {n_total:,}".replace(",", ".") + f" ({br(100 * n_ok / max(n_total, 1), 0)}%)"),
    (k4, "Abaixo de 0,4", f"{(vals < 0.4).sum():,}".replace(",", "."), "classes Muito baixa e Baixa"),
]:
    col.markdown(
        f"<div class='kpi'><div class='rotulo'>{rotulo}</div><div class='valor'>{valor}</div>"
        f"<div class='nota'>{nota}</div></div>",
        unsafe_allow_html=True,
    )
st.write("")

aba_mapa, aba_comp, aba_ficha, aba_tab, aba_sobre = st.tabs(
    ["🗺️ Mapa", "📊 Comparar indicadores", "🔎 Ficha", "📋 Tabela", "ℹ️ Sobre"]
)

# ----------------------------------------------------------------------------
# Mapa
# ----------------------------------------------------------------------------
with aba_mapa:
    c_mapa, c_lado = st.columns([3, 1.1])
    with c_mapa:
        if geo is None:
            st.warning(
                "Falta o arquivo de geometria em dados/. Rode o preparar_dados.py com a malha "
                "(veja o LEIAME) para gerar municipios_leve.geojson."
            )
        else:
            ids = set(df[id_col])
            gj = {"type": "FeatureCollection", "features": [f for f in geo["features"] if f["id"] in ids]}
            ordem = list(rotulos.values()) + ["Sem dados"]
            mapa_cor = {rotulos[k]: CORES[k] for k in rotulos} | {"Sem dados": COR_SEM}
            hover = {nome_col: True, cod: ":.2f", "_rotulo": True, f"{cod}_situacao": True, id_col: False}
            if eh_mun:
                hover["uf"] = True
            fig = px.choropleth_map(
                df,
                geojson=gj,
                locations=id_col,
                color="_rotulo",
                category_orders={"_rotulo": ordem},
                color_discrete_map=mapa_cor,
                hover_name=nome_col,
                hover_data={cod: ":.2f", "_rotulo": True, f"{cod}_situacao": True, id_col: False}
                | ({"uf": True} if eh_mun else {"ufs": True}),
                labels={"_rotulo": "Classe", cod: info["curto"], f"{cod}_situacao": "Situação",
                        "uf": "UF", "ufs": "UFs"},
                map_style="white-bg",
                opacity=0.92,
                zoom=3.5 if not ufs_alvo else 4.5,
                center={"lat": -15, "lon": -54},
            )
            fig.update_traces(marker_line_width=0.15 if eh_mun else 0.3, marker_line_color="#ffffff")
            if ufs_alvo:
                fig.update_maps(bounds=None)
                lons, lats = [], []
                for f in gj["features"]:
                    geom = f["geometry"]
                    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
                    for p in polys:
                        arr = np.asarray(p[0])
                        lons += [arr[:, 0].min(), arr[:, 0].max()]
                        lats += [arr[:, 1].min(), arr[:, 1].max()]
                if lons:
                    fig.update_layout(map_bounds={"west": min(lons) - 0.5, "east": max(lons) + 0.5,
                                                  "south": min(lats) - 0.5, "north": max(lats) + 0.5})
            fig.update_layout(
                height=680, margin=dict(l=0, r=0, t=0, b=0), showlegend=False,
                hoverlabel=dict(font_size=15, bgcolor="white"),
            )
            st.plotly_chart(fig, width="stretch", config={"displaylogo": False})
    with c_lado:
        st.markdown(f"#### {info['curto']}")
        st.caption(f"{'Quintis' if classificacao == 'Quintis' else 'Intervalos iguais'} · {escala}")
        cont = df["_rotulo"].value_counts()
        itens = [(rotulos[k], CORES[k]) for k in sorted(rotulos)] + [("Sem dados", COR_SEM)]
        total = max(len(df), 1)
        html = ""
        for rot, cor in itens:
            n = int(cont.get(rot, 0))
            pct = 100 * n / total
            html += (
                f"<div class='legenda-item'><div class='legenda-cor' style='background:{cor}'></div>"
                f"<div style='flex:1'>{rot}</div><div style='color:#52606d'><b>{br(n, 0)}</b>"
                f" · {br(pct, 0)}%</div></div>"
                f"<div style='height:6px;background:#e4e7eb;border-radius:3px;margin:0 0 8px 28px'>"
                f"<div style='height:6px;width:{pct:.1f}%;background:{cor};border-radius:3px'></div></div>"
            )
        st.markdown(html, unsafe_allow_html=True)
        st.write("")
        if classificacao == "Quintis":
            st.caption("Quintis calculados no Brasil todo: cada classe tem 20% das unidades com dado.")
        else:
            st.caption("Classe oficial do ISH: intervalos iguais de 0,2.")
        st.markdown(
            f"<div class='ficha'><b>Robustez (sensibilidade)</b><br>{info['robustez']}</div>",
            unsafe_allow_html=True,
        )

# ----------------------------------------------------------------------------
# Comparar indicadores
# ----------------------------------------------------------------------------
with aba_comp:
    st.markdown("#### Média de cada indicador por UF")
    st.caption("Média simples das unidades com dado. Quanto mais escuro o verde, melhor.")
    if eh_mun:
        por_uf = mun.groupby("uf")[CODIGOS].mean()
    else:
        por_uf = otto.dropna(subset=["uf_principal"]).groupby("uf_principal")[CODIGOS].mean()
    por_uf = por_uf.sort_values("H1")
    if ufs_alvo:
        por_uf = por_uf[por_uf.index.isin(ufs_alvo)]
    heat = go.Figure(
        go.Heatmap(
            z=por_uf.values,
            x=[INDICADORES[c]["curto"] for c in CODIGOS],
            y=por_uf.index,
            colorscale=[[0, "#f7fcf5"], [0.5, "#74c476"], [1, "#00441b"]],
            zmin=0, zmax=1,
            text=[[br(v) for v in linha] for linha in por_uf.values],
            texttemplate="%{text}",
            textfont={"size": 13},
            hovertemplate="%{y} · %{x}: %{text}<extra></extra>",
            xgap=2, ygap=2,
            colorbar=dict(title="0 a 1", thickness=12),
        )
    )
    heat.update_layout(
        height=max(320, 26 * len(por_uf) + 80), margin=dict(l=10, r=10, t=10, b=10),
        font=dict(size=15), xaxis=dict(side="top", tickfont=dict(size=16)), yaxis=dict(tickfont=dict(size=15)), plot_bgcolor="white", separators=",.",
    )
    st.plotly_chart(heat, width="stretch", config={"displaylogo": False})

    st.markdown("#### Um indicador contra o outro")
    ca, cb = st.columns(2)
    x_cod = ca.selectbox("Eixo horizontal", CODIGOS, index=0, format_func=lambda c: INDICADORES[c]["curto"])
    y_cod = cb.selectbox("Eixo vertical", CODIGOS, index=3, format_func=lambda c: INDICADORES[c]["curto"])
    par = df.dropna(subset=[x_cod, y_cod])
    if x_cod != y_cod and len(par) > 2:
        rho = par[[x_cod, y_cod]].corr(method="spearman").iloc[0, 1]
        sc = px.scatter(
            par, x=x_cod, y=y_cod, hover_name=nome_col,
            labels={x_cod: INDICADORES[x_cod]["curto"], y_cod: INDICADORES[y_cod]["curto"]},
            opacity=0.45,
        )
        sc.update_traces(marker=dict(size=8, color="#2b6cb0", line=dict(width=0)))
        sc.update_layout(
            height=520, margin=dict(l=10, r=10, t=40, b=10), font=dict(size=15), separators=",.",
            plot_bgcolor="white", title=dict(text=f"{len(par):,}".replace(",", ".") + f" unidades com os dois dados · Spearman ρ = {br(rho)}", font=dict(size=15)),
        )
        sc.update_xaxes(range=[-0.02, 1.02], gridcolor="#eef0f3", tickfont=dict(size=15), title_font=dict(size=16))
        sc.update_yaxes(range=[-0.02, 1.02], gridcolor="#eef0f3", tickfont=dict(size=15), title_font=dict(size=16))
        st.plotly_chart(sc, width="stretch", config={"displaylogo": False})
    else:
        st.info("Escolha dois indicadores diferentes.")

    st.markdown("#### Correlação entre os indicadores (Spearman)")
    corr = df[CODIGOS].corr(method="spearman").rename(index=lambda c: INDICADORES[c]["curto"],
                                                      columns=lambda c: INDICADORES[c]["curto"])
    st.dataframe(corr.style.format(lambda v: br(v)).background_gradient(cmap="RdBu", vmin=-1, vmax=1),
                 width="stretch")

# ----------------------------------------------------------------------------
# Ficha de um município ou ottobacia
# ----------------------------------------------------------------------------
with aba_ficha:
    if eh_mun:
        opcoes = df.sort_values(["uf", "municipio"])
        rotulo_op = opcoes["municipio"] + " (" + opcoes["uf"] + ")"
    else:
        opcoes = df.sort_values("wts_pk")
        rotulo_op = "Ottobacia " + opcoes["wts_pk"] + " · " + opcoes["ufs"].fillna("sem UF")
    escolha = st.selectbox(f"Escolha {'o município' if eh_mun else 'a ottobacia'}", rotulo_op.tolist())
    linha = opcoes.loc[rotulo_op == escolha].iloc[0]
    st.markdown(f"### {escolha}")
    barras = pd.DataFrame({
        "indicador": [INDICADORES[c]["curto"] for c in CODIGOS],
        "valor": [linha[c] for c in CODIGOS],
        "classe": [linha[f"{c}_classe"] for c in CODIGOS],
    })
    fb = go.Figure(go.Bar(
        y=barras["indicador"], x=barras["valor"].fillna(0), orientation="h",
        marker=dict(color=[CORES.get(int(k), COR_SEM) if pd.notna(k) else COR_SEM for k in barras["classe"]],
                    line=dict(width=0)),
        text=[br(v) if pd.notna(v) else "Sem dados" for v in barras["valor"]],
        textposition="outside", textfont=dict(size=15),
        hovertemplate="%{y}: %{text}<extra></extra>", width=0.55,
    ))
    fb.update_layout(height=320, margin=dict(l=10, r=40, t=10, b=10), font=dict(size=16), separators=",.",
                     plot_bgcolor="white", xaxis=dict(range=[0, 1.12], gridcolor="#eef0f3"),
                     yaxis=dict(autorange="reversed", tickfont=dict(size=16)))
    st.plotly_chart(fb, width="stretch", config={"displaylogo": False})
    cols = st.columns(4)
    for c, col in zip(CODIGOS, cols):
        k = linha[f"{c}_classe"]
        q = linha[f"{c}_quintil"]
        col.markdown(
            f"<div class='ficha'><b>{INDICADORES[c]['curto']}</b><br>"
            f"Classe: {NOMES_CLASSE.get(int(k), '–') if pd.notna(k) else 'Sem dados'}<br>"
            f"Quintil: {'Q' + str(int(q)) if pd.notna(q) else '–'}<br>"
            f"<span style='color:#7b8794;font-size:.85rem'>{linha[f'{c}_situacao']}</span></div>",
            unsafe_allow_html=True,
        )

# ----------------------------------------------------------------------------
# Tabela
# ----------------------------------------------------------------------------
with aba_tab:
    if eh_mun:
        cols = ["codigo_ibge", "municipio", "uf", "regiao"]
    else:
        cols = ["wts_pk", "uf_principal", "ufs", "area_otto_km2"]
    for c in CODIGOS:
        cols += [c, f"{c}_classe", f"{c}_quintil"]
    tabela = df[cols].copy()
    tabela = tabela.rename(columns={**{f"{c}_classe": f"{c} classe" for c in CODIGOS},
                                    **{f"{c}_quintil": f"{c} quintil" for c in CODIGOS}})
    st.dataframe(
        tabela, width="stretch", height=560, hide_index=True,
        column_config={c: st.column_config.ProgressColumn(c, min_value=0, max_value=1, format="%.2f")
                       for c in CODIGOS},
    )
    st.download_button(
        "Baixar esta tabela (CSV)",
        tabela.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
        file_name=f"ISH2025_humana_{'municipios' if eh_mun else 'ottobacias'}.csv",
        mime="text/csv",
    )

# ----------------------------------------------------------------------------
# Sobre
# ----------------------------------------------------------------------------
with aba_sobre:
    st.markdown(
        "Todos os indicadores vão de 0 a 1, e **maior é melhor**. A classe oficial do ISH usa intervalos "
        "iguais de 0,2; os quintis servem para comparar posições relativas. Município sem dado aparece "
        "como **Sem dados** e não entra como zero. Na escala de ottobacia N4, os valores municipais são "
        "distribuídos pela fração de área de cada município dentro da ottobacia."
    )
    for c in CODIGOS:
        i = INDICADORES[c]
        st.markdown(
            f"<div class='ficha'><b>{c} · {i['nome']}</b><br>"
            f"<b>Fonte:</b> {i['fonte']}<br><b>Município:</b> {i['formula']}<br>"
            f"<b>Ottobacia N4:</b> {i['otto']}<br><b>Robustez na análise de sensibilidade:</b> {i['robustez']}</div>",
            unsafe_allow_html=True,
        )
