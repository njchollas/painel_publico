from pathlib import Path

from kedro.io import AbstractDataset


def ler_pasta(pasta):
    return tuple(
        (str(arquivo.relative_to(pasta)), arquivo.read_bytes())
        for arquivo in sorted(pasta.rglob("instancia.csv"))
    )


class ArquivosMunicipais(AbstractDataset):
    def __init__(self, pasta):
        self.pasta = Path(pasta)

    def _load(self):
        return ler_pasta(self.pasta)

    def _save(self, dados):
        raise NotImplementedError("A fonte MSC é somente para leitura.")

    def _describe(self):
        return {"pasta": str(self.pasta)}
