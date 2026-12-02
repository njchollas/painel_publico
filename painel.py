from pathlib import Path

import pandas as pd
import streamlit as tela
from kedro.io import DatasetError as ErroDeDados

from painel_fiscal.fluxos.fiscal.fluxo import calcular_indicadores
from painel_fiscal.fontes import ler_pasta
from painel_fiscal.conciliacao import comparar_publicados


NOMES = {"4312476": "Morro Reuter (RS)"}
ROTULOS = {
    "rcl": "Receita Corrente Líquida",
    "rcl_ajustada": "RCL ajustada para pessoal",
    "dtp": "Despesa Total com Pessoal",
    "percentual": "Despesa com pessoal sobre a RCL ajustada",
    "receitas_correntes": "Receitas correntes",
    "deducoes_receita": "Deduções da receita",
    "rcl_mensal": "Parcela mensal da RCL",
    "pessoal_bruto": "Despesa bruta com pessoal",
    "deducoes_pessoal": "Deduções da despesa com pessoal",
    "pessoal_liquido": "Parcela mensal líquida da despesa com pessoal",
    "competencia": "Competência",
    "terceirizacao": "Terceirização computada",
    "indenizacoes": "Indenizações por demissão",
    "inativos_vinculados": "Inativos e pensionistas com recursos vinculados",
    "agentes_vinculados": "Agentes de saúde e endemias com recursos vinculados",
    "restos_considerados": "Restos a pagar não processados",
}


def formatar_numero(valor):
    return f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))


def formatar_dinheiro(valor):
    return "Indisponível" if pd.isna(valor) else f"R$ {formatar_numero(valor)}"


@tela.cache_data(max_entries=4, show_spinner="Apurando os dados da MSC…")
def processar(arquivos):
    return calcular_indicadores(arquivos)


def exibir_painel():
    tela.set_page_config(page_title="Painel Fiscal Municipal", layout="wide")
    tela.title("Painel Fiscal Municipal")
    tela.write("Veja a receita do município e quanto dela é comprometido com pessoal.")
    fonte = tela.sidebar.radio("Origem dos dados", ["Morro Reuter", "Arquivos enviados"])
    if fonte == "Morro Reuter":
        arquivos = ler_pasta(Path(__file__).resolve().parent / "Morro Reuer")
    else:
        enviados = tela.sidebar.file_uploader(
            "Selecione os CSVs mensais da MSC", type="csv", accept_multiple_files=True,
            help="Você pode enviar arquivos de vários municípios e competências juntos.",
        )
        arquivos = tuple((arquivo.name, arquivo.getvalue()) for arquivo in enviados)
    if not arquivos:
        tela.info("Selecione os CSVs mensais da Matriz de Saldos Contábeis para visualizar a apuração.")
        return
    try:
        indicadores = processar(arquivos)
    except (ValueError, ErroDeDados) as erro:
        tela.error(str(erro.__cause__ or erro))
        return
    municipio = tela.sidebar.selectbox(
        "Município", indicadores["municipio"].unique(),
        format_func=lambda codigo: NOMES.get(codigo, f"Município {codigo}"),
    )
    dados = indicadores[indicadores["municipio"].eq(municipio)].set_index("competencia")
    competencias = dados.index[dados["receitas_correntes"].notna()]
    competencia = tela.sidebar.selectbox(
        "Mês de referência", list(reversed(competencias)),
        format_func=lambda mes: mes.strftime("%m/%Y"),
    )
    selecionado = dados.loc[competencia]
    tela.header(NOMES.get(municipio, f"Município {municipio}"))
    tela.caption(f"Fonte: Matriz de Saldos Contábeis · referência {competencia:%m/%Y} · despesa do Poder Executivo")
    tela.caption("Painel acadêmico com apuração própria. Consulte a aba Conciliação para comparar com os demonstrativos publicados.")
    resumo, evolucao, composicao, conciliacao = tela.tabs(
        ["Indicadores", "Evolução mensal", "Composição", "Conciliação"]
    )
    with resumo:
        tela.subheader("Indicadores dos últimos 12 meses")
        receita, despesa, proporcao = tela.columns(3)
        receita.metric("Receita Corrente Líquida", formatar_dinheiro(selecionado["rcl"]))
        despesa.metric("Despesa Total com Pessoal", formatar_dinheiro(selecionado["dtp"]))
        percentual = selecionado["percentual"]
        proporcao.metric(
            "Receita ajustada comprometida com pessoal",
            "Indisponível" if pd.isna(percentual) else f"{formatar_numero(percentual)}%",
        )
        tela.caption(f"Receita ajustada usada para o percentual: {formatar_dinheiro(selecionado['rcl_ajustada'])}.")
        if selecionado[["rcl", "dtp"]].isna().any():
            tela.info("Os acumulados exigem 12 competências consecutivas com dados. A despesa total também usa a posição de restos a pagar de dezembro.")
    with evolucao:
        tela.subheader("Movimentação registrada a cada mês")
        grafico = dados[["rcl_mensal", "pessoal_liquido"]].rename(columns=ROTULOS)
        grafico.index = grafico.index.to_timestamp()
        tela.line_chart(grafico, x_label="Competência", y_label="Valor em reais")
    with composicao:
        tela.subheader("Composição no mês selecionado")
        campos = ["receitas_correntes", "deducoes_receita", "rcl_mensal",
                  "pessoal_bruto", "terceirizacao", "deducoes_pessoal", "indenizacoes",
                  "inativos_vinculados", "agentes_vinculados", "pessoal_liquido",
                  "restos_considerados"]
        tabela = selecionado[campos].rename(index=ROTULOS).map(formatar_dinheiro)
        tela.dataframe(tabela.rename_axis("Componente").reset_index(name="Valor em reais"), hide_index=True)
        tela.caption(
            "A apuração usa os movimentos de crédito e débito e os filtros de conta, natureza, poder e fonte. "
            "Os restos a pagar consideram os cancelamentos vinculados à inscrição de dezembro na MSC."
        )
        exportacao = dados.reset_index().rename(columns=ROTULOS).to_csv(index=False, sep=";", decimal=",")
        tela.download_button("Baixar dados da apuração", exportacao.encode("utf-8-sig"),
                             file_name=f"apuracao_{municipio}.csv", mime="text/csv")
    with conciliacao:
        tela.subheader("Comparação com o RREO e o RGF publicados")
        arquivo = Path(__file__).with_name("referencias_publicadas.csv")
        comparacao = comparar_publicados(dados, municipio, competencia, arquivo)
        if comparacao.empty:
            tela.info("Ainda não há demonstrativo cadastrado para este município e competência.")
            return
        if comparacao["situacao"].eq("Divergente").any():
            tela.warning("Há diferenças nesta competência. A tabela mostra o valor apurado menos o publicado.")
        for coluna in ["valor", "apurado", "diferenca"]:
            unidade = "p.p." if coluna == "diferenca" else "%"
            comparacao[coluna] = [
                ("Indisponível" if pd.isna(valor) else f"{formatar_numero(valor)} {unidade}")
                if indicador == "percentual" else formatar_dinheiro(valor)
                for indicador, valor in zip(comparacao["indicador"], comparacao[coluna])
            ]
        comparacao["indicador"] = comparacao["indicador"].map(ROTULOS)
        tela.dataframe(comparacao[["indicador", "apurado", "valor", "diferenca", "situacao", "origem"]].rename(columns={
            "indicador": "Indicador", "apurado": "Apurado pela MSC", "valor": "Publicado",
            "diferenca": "Diferença", "situacao": "Resultado", "origem": "Fonte publicada",
        }), hide_index=True)
        if municipio == "4312476" and str(competencia) == "2026-06":
            tela.caption(
                "A MSC registra dois cancelamentos vinculados aos restos inscritos em dezembro de 2025. "
                "O RGF publicado mantém o valor integral da inscrição."
            )


exibir_painel()
