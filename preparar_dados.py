"""
Prepara os dados do Painel da Dimensão Humana do ISH (ano de referência 2025).

Junta as tabelas de resultado de H1 a H4 (município e ottobacia N4) em dois
arquivos leves e gera as geometrias simplificadas usadas nos mapas.

Uso no Colab (o notebook Painel_Humana_Colab.ipynb já chama isto):
    python preparar_dados.py --resultados "/content/drive/MyDrive/ISH_NOVA_METODOLOGIA/01_Dimensao_Humana/Resultados" \
                             --malha "/content/drive/MyDrive/ISH_NOVA_METODOLOGIA/00_Bases_Referencia/Malhas_IBGE/BR_Municipios_2022.gpkg"

Sem argumentos, usa os arquivos que já estão na pasta dados/ ao lado deste script.
"""
import argparse
import glob
import os
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
DADOS = AQUI / "dados"

# nome do arquivo de resultado (sem extensão) -> (código, coluna do valor)
FONTES_MUN = {
    "H1": ("H1_Cobertura_SINISA_Municipal", "H1"),
    "H2": ("SAN_Saneamento_Basico_Municipal", "SAN"),
    "H3": ("H3_Potabilidade_Municipal", "H3"),
    "H4": ("H4_Intermitencia_SINISA_Municipal", "H4"),
}
FONTES_OTTO = {
    "H1": ("H1_Cobertura_SINISA_Otto_N4", "H1_otto"),
    "H2": ("SAN_Saneamento_Basico_Otto_N4", "SAN_otto"),
    "H3": ("H3_Potabilidade_Otto_N4", "H3_otto"),
    "H4": ("H4_Intermitencia_Otto_N4", "H4_otto"),
}
INTERSECAO = "H1_Intersecao_Municipio_Otto_N4"

# valores brutos (antes da normalização 0–1), em %: (coluna de origem, nova coluna, fator)
BRUTO_MUN = {
    "H1": [("IAG0001", "H1_bruto_IAG0001", 1)],
    "H2": [("SAN_esgoto", "H2_bruto_esgoto", 100), ("SAN_residuos", "H2_bruto_residuos", 100)],
    "H3": [("H3_ecoli", "H3_bruto_ecoli", 100), ("H3_coliformes", "H3_bruto_coliformes", 100),
           ("H3_turbidez", "H3_bruto_turbidez", 100), ("H3_cloro", "H3_bruto_cloro", 100)],
    "H4": [("IAG3007", "H4_bruto_IAG3007", 1), ("eventos", "H4_bruto_eventos", 1)],
}
BRUTO_OTTO = {
    "H1": [("H1_otto_100", "H1_bruto_IAG0001", 1)],
    "H2": [("SAN_otto_esgoto", "H2_bruto_esgoto", 100), ("SAN_otto_residuos", "H2_bruto_residuos", 100)],
    "H3": [("H3_ecoli_otto", "H3_bruto_ecoli", 100), ("H3_coliformes_otto", "H3_bruto_coliformes", 100),
           ("H3_turbidez_otto", "H3_bruto_turbidez", 100), ("H3_cloro_otto", "H3_bruto_cloro", 100)],
    "H4": [],
}


def com_brutos(d, sub, id_col, regras):
    for orig, nova, fator in regras:
        if orig in d.columns:
            sub[nova] = pd.to_numeric(d[orig], errors="coerce").values * fator
    return sub


def achar(nome, pasta_resultados):
    """Procura nome.parquet (ou .csv) em dados/ ou, se dada, na pasta de resultados."""
    candidatos = []
    if pasta_resultados:
        for ext in ("parquet", "csv"):
            candidatos += glob.glob(os.path.join(pasta_resultados, "**", f"{nome}.{ext}"), recursive=True)
    for ext in ("parquet", "csv"):
        p = DADOS / "fontes" / f"{nome}.{ext}"
        if p.exists():
            candidatos.append(str(p))
    if not candidatos:
        raise FileNotFoundError(f"Não achei {nome}.parquet nem .csv")
    # o mais recente ganha
    caminho = max(candidatos, key=os.path.getmtime)
    print(f"  {nome}: {caminho}")
    if caminho.endswith(".parquet"):
        return pd.read_parquet(caminho)
    return pd.read_csv(caminho, dtype={"codigo_ibge": str})


def montar_municipal(res):
    base = None
    for cod, (arq, col) in FONTES_MUN.items():
        d = achar(arq, res)
        d["codigo_ibge"] = d["codigo_ibge"].astype(str).str[:7]
        sub = d[["codigo_ibge", col, "classe", "classe_quintil", "situacao"]].rename(
            columns={col: cod, "classe": f"{cod}_classe", "classe_quintil": f"{cod}_quintil",
                     "situacao": f"{cod}_situacao"})
        sub = com_brutos(d, sub, "codigo_ibge", BRUTO_MUN[cod])
        if base is None:
            base = d[["codigo_ibge", "municipio", "uf", "regiao"]].merge(sub, on="codigo_ibge", how="left")
        else:
            base = base.merge(sub, on="codigo_ibge", how="outer")
    # completa nome/UF quando algum município só existe numa das tabelas
    return base.sort_values("codigo_ibge").reset_index(drop=True)


def montar_otto(res):
    base = None
    for cod, (arq, col) in FONTES_OTTO.items():
        d = achar(arq, res)
        sub = d[["wts_pk", col, "classe", "classe_quintil", "situacao"]].rename(
            columns={col: cod, "classe": f"{cod}_classe", "classe_quintil": f"{cod}_quintil",
                     "situacao": f"{cod}_situacao"})
        sub = com_brutos(d, sub, "wts_pk", BRUTO_OTTO[cod])
        if base is None:
            base = d[["wts_pk", "area_otto_km2", "municipios_total"]].merge(sub, on="wts_pk", how="left")
        else:
            base = base.merge(sub, on="wts_pk", how="outer")
    base["wts_pk"] = base["wts_pk"].astype(str)

    # UF principal (maior área) e todas as UFs que a ottobacia toca, pela interseção com os municípios
    inter = achar(INTERSECAO, res)
    inter["uf_cod"] = inter["codigo_ibge"].astype(str).str[:2]
    inter["wts_pk"] = inter["wts_pk"].astype(str)
    cod_uf = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
              "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
              "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
              "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF"}
    inter["uf"] = inter["uf_cod"].map(cod_uf)
    area_uf = inter.groupby(["wts_pk", "uf"], as_index=False)["area_inter_km2"].sum()
    area_uf = area_uf[area_uf["area_inter_km2"] >= 1]  # ignora toques de borda < 1 km²
    principal = area_uf.sort_values("area_inter_km2", ascending=False).drop_duplicates("wts_pk")
    todas = area_uf.groupby("wts_pk")["uf"].apply(lambda s: ",".join(sorted(s))).rename("ufs")
    base = base.merge(principal[["wts_pk", "uf"]].rename(columns={"uf": "uf_principal"}), on="wts_pk", how="left")
    base = base.merge(todas, on="wts_pk", how="left")
    return base


def simplificar(gdf, id_col, tolerancia_m, saida):
    import geopandas as gpd  # noqa: F401
    g = gdf[[id_col, "geometry"]].copy()
    g = g.to_crs(5880)
    g["geometry"] = g.geometry.simplify(tolerancia_m, preserve_topology=True)
    g = g.to_crs(4326)
    g[id_col] = g[id_col].astype(str)
    g.to_file(saida, driver="GeoJSON", COORDINATE_PRECISION=4)
    print(f"  geometria salva: {saida} ({os.path.getsize(saida) / 1e6:.1f} MB)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resultados", help="Pasta 01_Dimensao_Humana/Resultados no Drive")
    ap.add_argument("--malha", help="BR_Municipios_2022.gpkg (camada municipios_2022)")
    ap.add_argument("--otto", help="Geometria das ottobacias N4 (gpkg ou geojson); opcional")
    ap.add_argument("--tolerancia", type=float, default=1500, help="Simplificação em metros (padrão 1500)")
    a = ap.parse_args()
    DADOS.mkdir(exist_ok=True)

    print("Tabelas municipais")
    mun = montar_municipal(a.resultados)
    mun.to_parquet(DADOS / "humana_municipal.parquet", index=False)
    print("Tabelas de ottobacias")
    otto = montar_otto(a.resultados)
    otto.to_parquet(DADOS / "humana_otto_n4.parquet", index=False)
    print(f"  {len(mun)} municípios, {len(otto)} ottobacias")

    if a.malha:
        import geopandas as gpd
        print("Malha municipal")
        g = gpd.read_file(a.malha, layer="municipios_2022") if a.malha.endswith(".gpkg") else gpd.read_file(a.malha)
        if "codigo_ibge" not in g.columns:
            for c in ("CD_MUN", "cd_mun", "code_muni", "id"):
                if c in g.columns:
                    g = g.rename(columns={c: "codigo_ibge"})
                    break
        g["codigo_ibge"] = g["codigo_ibge"].astype(str).str[:7]
        simplificar(g, "codigo_ibge", a.tolerancia, DADOS / "municipios_leve.geojson")
    if a.otto:
        import geopandas as gpd
        print("Malha de ottobacias")
        simplificar(gpd.read_file(a.otto), "wts_pk", a.tolerancia, DADOS / "otto_n4_leve.geojson")
    print("Pronto.")


if __name__ == "__main__":
    main()
