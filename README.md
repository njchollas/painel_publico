# painel_publico
A ideia desse projeto é gerar um painel que facilite a conferência das contas públicas com enfoque em RCL e DTP, excluindo-se dados do MSC

# Painel Fiscal Municipal

Primeira versão para explorar a Receita Corrente Líquida (RCL) e a Despesa Total com Pessoal (DTP) a partir da Matriz de Saldos Contábeis (MSC).

## Executar localmente

```powershell
python -m pip install -e .
python -m streamlit run painel.py
```

O painel abre com os arquivos locais de Morro Reuter. Para analisar outra cidade, escolha **Arquivos enviados** e selecione os CSVs mensais originais. O painel identifica o município e a competência no cabeçalho, inclusive quando há cidades diferentes no mesmo envio. Municípios sem nome cadastrado aparecem pelo código do IBGE. Envie um único arquivo por município e mês.

## Executar somente a apuração

```powershell
kedro run
```
