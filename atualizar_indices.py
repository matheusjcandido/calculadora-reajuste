#!/usr/bin/env python3
"""Atualiza os indices de precos da calculadora de reajuste e gera o HTML unico.

Fontes (todas publicas, sem chave de acesso):
- IBGE, SIDRA (tabelas 1737 e 1736): numeros-indices do IPCA e do INPC. A variacao do
  ciclo sai da divisao dos numeros-indices (I / I0), e nao do produto das variacoes
  mensais arredondadas a duas casas; as variacoes mensais gravadas derivam dos indices.
- Banco Central, SGS: IPCA-E, IGP-M, IGP-DI, IGP-10, IPA-DI, INCC-DI, INCC-M e IPC-Fipe.
- IBGE, SIDRA (tabela 2296): SINAPI, custo medio do m2, variacao mensal (Brasil e Parana).
- Ipea, Carta de Conjuntura: ICTI, planilha "serie completa" do post mais recente.

Uso:
    python3 atualizar_indices.py            # busca os indices e gera o HTML
    python3 atualizar_indices.py --so-montar # so gera o HTML com o indices.json atual

Regras de seguranca: se uma fonte falhar ou devolver menos meses do que ja existem,
a serie anterior e mantida. O indices.json so muda quando algum valor muda.
"""
import datetime as dt
import io
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

PASTA = Path(__file__).resolve().parent
ARQ_DADOS = PASTA / "indices.json"
ARQ_MODELO = PASTA / "modelo.html"
ARQ_SAIDA = PASTA / "index.html"  # publicado pelo GitHub Pages
INICIO = (2016, 1)

SERIES = [
    # chave, nome, orgao, fonte, codigo, descricao
    ("ipca", "IPCA", "IBGE", "sidrani", "1737/2266/N1/all", "Inflação oficial ao consumidor. Índice mais usado em contratos de serviços e fornecimento."),
    ("inpc", "INPC", "IBGE", "sidrani", "1736/2289/N1/all", "Consumidor de 1 a 5 salários mínimos."),
    ("ipcae", "IPCA-E", "IBGE", "sgs", "10764", "IPCA-15 consolidado por trimestre. Comum em atos do Judiciário e em precatórios."),
    ("igpm", "IGP-M", "FGV", "sgs", "189", "Comum em locação de imóveis."),
    ("igpdi", "IGP-DI", "FGV", "sgs", "190", "Índice geral, mês cheio."),
    ("igp10", "IGP-10", "FGV", "sgs", "7447", "Índice geral, coleta do dia 11 ao dia 10."),
    ("ipadi", "IPA-DI", "FGV", "sgs", "225", "Preços ao produtor. Usado em fornecimento de insumos e materiais."),
    ("incc", "INCC-DI", "FGV", "sgs", "192", "Custo da construção, mês cheio."),
    ("inccm", "INCC-M", "FGV", "sgs", "7456", "Custo da construção, coleta do dia 21 ao dia 20."),
    ("sinapi", "SINAPI (Brasil)", "IBGE/Caixa", "sidra", "2296/1196/N1/all", "Custo médio do m² da construção civil, Brasil."),
    ("sinapipr", "SINAPI (Paraná)", "IBGE/Caixa", "sidra", "2296/1196/N3/41", "Custo médio do m² da construção civil, Paraná."),
    ("ipcfipe", "IPC-Fipe", "Fipe", "sgs", "193", "Consumidor no município de São Paulo."),
    ("icti", "ICTI", "Ipea", "ipea", "ICTI", "Custo da tecnologia da informação. Usado em contratos de TI."),
]

UA = {"User-Agent": "calculadora-reajuste/1.0", "Accept": "application/json, */*"}


def baixar(url, tempo=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=tempo) as r:
        return r.read()


def mes_abs(a, m):
    return a * 12 + (m - 1)


def mes_txt(x):
    return f"{x // 12:04d}-{x % 12 + 1:02d}"


INI = mes_abs(*INICIO)


def contiguo(mapa):
    """Converte {mes_abs: valor} em lista contigua a partir de INICIO."""
    out = []
    x = INI
    while x in mapa:
        out.append(mapa[x])
        x += 1
    return out


def buscar_sgs(cod):
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{cod}/dados?formato=json&dataInicial=01/{INICIO[1]:02d}/{INICIO[0]}"
    dados = json.loads(baixar(url))
    mapa = {}
    for o in dados:
        d, m, a = (int(p) for p in o["data"].split("/"))
        mapa[mes_abs(a, m)] = round(float(str(o["valor"]).replace(",", ".")), 6)
    return {"v": contiguo(mapa)}


def buscar_sidra(cod):
    tab, var, niv, loc = cod.split("/")
    hoje = dt.date.today()
    n = mes_abs(hoje.year, hoje.month) - INI + 3
    url = f"https://servicodados.ibge.gov.br/api/v3/agregados/{tab}/periodos/-{n}/variaveis/{var}?localidades={niv}[{loc}]"
    dados = json.loads(baixar(url))
    serie = dados[0]["resultados"][0]["series"][0]["serie"]
    mapa = {}
    for per, val in serie.items():
        try:
            mapa[mes_abs(int(per[:4]), int(per[4:]))] = round(float(val), 6)
        except (TypeError, ValueError):
            pass
    return {"v": contiguo(mapa)}


def buscar_sidra_ni(cod):
    """Numeros-indices do IBGE (ex.: IPCA, tabela 1737, variavel 2266) desde o mes
    anterior ao inicio. Grava n (indices), n0 (mes anterior ao inicio) e v (variacoes
    mensais exatas, derivadas dos indices)."""
    tab, var, niv, loc = cod.split("/")
    hoje = dt.date.today()
    p0 = mes_txt(INI - 1).replace("-", "")
    p1 = f"{hoje.year:04d}{hoje.month:02d}"
    url = f"https://servicodados.ibge.gov.br/api/v3/agregados/{tab}/periodos/{p0}-{p1}/variaveis/{var}?localidades={niv}[{loc}]"
    dados = json.loads(baixar(url))
    serie = dados[0]["resultados"][0]["series"][0]["serie"]
    num = {}
    for per, val in serie.items():
        try:
            num[mes_abs(int(per[:4]), int(per[4:]))] = float(val)
        except (TypeError, ValueError):
            pass
    if INI - 1 not in num:
        raise ValueError("serie sem o mes anterior ao inicio")
    n = []
    x = INI
    while x in num:
        n.append(num[x])
        x += 1
    n0 = num[INI - 1]
    ant = [n0] + n[:-1]
    v = [round((a / b - 1) * 100, 10) for a, b in zip(n, ant)]
    return {"v": v, "n": n, "n0": n0}


def buscar_icti():
    import openpyxl

    busca = baixar("https://www.ipea.gov.br/cartadeconjuntura/index.php/?s=ICTI").decode("utf-8", "replace")
    posts = []
    for u in re.findall(r"https://www\.ipea\.gov\.br/cartadeconjuntura/index\.php/20\d\d/\d\d/[^\"'#\s]*icti[^\"'#\s]*", busca, re.I):
        if u not in posts:
            posts.append(u)
    for post in posts[:4]:
        html = baixar(post).decode("utf-8", "replace")
        planilhas = [u for u in re.findall(r"https?://[^\"'\s]+\.xlsx", html, re.I) if "icti" in u.lower()]
        if not planilhas:
            continue
        url = planilhas[0].replace(" ", "%20")
        url = urllib.parse.quote(url, safe=":/%?=&")
        wb = openpyxl.load_workbook(io.BytesIO(baixar(url, 120)), data_only=True, read_only=True)
        ws = wb[wb.sheetnames[0]]
        num = {}
        for linha in ws.iter_rows(values_only=True):
            if not linha or linha[0] is None or not isinstance(linha[1], (int, float)):
                continue
            d = linha[0]
            if isinstance(d, (int, float)):
                d = dt.date(1899, 12, 30) + dt.timedelta(days=int(d))
            if not isinstance(d, (dt.date, dt.datetime)):
                continue
            num[mes_abs(d.year, d.month)] = float(linha[1])
        if INI - 1 not in num:
            raise ValueError("planilha do ICTI sem o mes anterior ao inicio")
        n = []
        x = INI
        while x in num:
            n.append(round(num[x], 10))
            x += 1
        n0 = round(num[INI - 1], 10)
        ant = [n0] + n[:-1]
        v = [round((a / b - 1) * 100, 10) for a, b in zip(n, ant)]
        return {"v": v, "n": n, "n0": n0, "planilha": url}
    raise ValueError("nenhuma planilha do ICTI encontrada nos posts recentes do Ipea")


BUSCA = {"sgs": buscar_sgs, "sidra": buscar_sidra, "sidrani": buscar_sidra_ni, "ipea": lambda cod: buscar_icti()}


def validar(chave, novo):
    v = novo["v"]
    if not v:
        raise ValueError("serie vazia")
    ruins = [x for x in v if not isinstance(x, (int, float)) or abs(x) > 30]
    if ruins:
        raise ValueError(f"valores fora do esperado: {ruins[:3]}")


def atualizar(dados):
    series = dados.setdefault("series", {})
    mudou = False
    avisos = []
    for chave, nome, org, fonte, cod, desc in SERIES:
        atual = series.get(chave, {})
        meta = {"nome": nome, "org": org, "fonte": fonte, "codigo": cod, "desc": desc}
        try:
            novo = BUSCA[fonte](cod)
            validar(chave, novo)
            if len(novo["v"]) < len(atual.get("v", [])):
                raise ValueError(f"fonte devolveu {len(novo['v'])} meses; ja havia {len(atual['v'])}")
            item = {**meta, **novo}
        except Exception as e:  # mantem o que ja havia
            avisos.append(f"{nome}: {e}")
            item = {**atual, **meta}
            item.setdefault("v", [])
        if item.get("v"):
            item["ultimo"] = mes_txt(INI + len(item["v"]) - 1)
        if item != atual:
            mudou = True
        series[chave] = item
    ordem = [s[0] for s in SERIES]
    dados["series"] = {k: series[k] for k in ordem if k in series}
    return mudou, avisos


def montar(dados):
    modelo = ARQ_MODELO.read_text(encoding="utf-8")
    if "__DATA__" not in modelo:
        raise SystemExit("modelo.html sem o marcador __DATA__")
    html = modelo.replace("__DATA__", json.dumps(dados, ensure_ascii=False, separators=(",", ":")))
    if not html.lstrip().lower().startswith("<!doctype"):
        # o modelo e um fragmento (formato do artifact do Claude); o arquivo
        # distribuido precisa declarar UTF-8, senao os acentos saem errados
        html = (
            '<!doctype html>\n<html lang="pt-BR">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            + html.rstrip() + "\n</html>\n"
        )
    ARQ_SAIDA.write_text(html, encoding="utf-8")


def main():
    dados = json.loads(ARQ_DADOS.read_text(encoding="utf-8")) if ARQ_DADOS.exists() else {}
    dados["inicio"] = mes_txt(INI)
    if "--so-montar" not in sys.argv:
        mudou, avisos = atualizar(dados)
        for a in avisos:
            print("AVISO:", a)
        if mudou:
            dados["atualizado_em"] = dt.date.today().isoformat()
            print("Indices atualizados.")
        else:
            print("Nenhum indice novo.")
        for k, s in dados["series"].items():
            print(f"  {s['nome']}: ate {s.get('ultimo', '-')}")
        ARQ_DADOS.write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    montar(dados)
    print("Gerado", ARQ_SAIDA.name)


if __name__ == "__main__":
    main()
