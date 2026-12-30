"""Testes do caso de uso `ParsearArquivoSpedUseCase`."""

from __future__ import annotations

from io import BytesIO

import pytest

from application.dto.sped_dto import ParsearArquivoSpedComando
from application.use_cases.parsear_arquivo_sped import ParsearArquivoSpedUseCase
from domain.exceptions.sped import CNPJNaoConfere, SpedFormatoInvalido, SpedRegistroDesconhecido
from tests.unit.application.fakes import (
    GeradorIdSequencial,
    RelogioFixo,
    RepositorioRegistrosSpedFake,
)

CNPJ_TESTE = "12345678000199"
COMPETENCIA = "2026-03"


def _montar_arquivo(*linhas: str) -> BytesIO:
    """Monta um BytesIO com linhas CRLF (formato SPED)."""
    conteudo = "\r\n".join(linhas) + "\r\n"
    return BytesIO(conteudo.encode("ascii"))


def _usar_caso_uso(
    *, tamanho_lote: int = 2_000
) -> tuple[
    ParsearArquivoSpedUseCase,
    RepositorioRegistrosSpedFake,
]:
    repo = RepositorioRegistrosSpedFake()
    caso = ParsearArquivoSpedUseCase(
        repositorio=repo,
        relogio=RelogioFixo(),
        gerador_id=GeradorIdSequencial(),
        tamanho_lote=tamanho_lote,
    )
    return caso, repo


@pytest.mark.asyncio
async def test_deve_processar_arquivo_minimo_0000_e_persistir_lote_final() -> None:
    """Arquivo com so o 0000 (header) deve ser processado e persistido."""
    # Arrange
    caso, repo = _usar_caso_uso()
    arquivo = _montar_arquivo(f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|")

    # Act
    resultado = await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA,
            arquivo_bytes=arquivo,
        )
    )

    # Assert
    assert resultado.itens_total == 1
    assert resultado.itens_processados == 1
    assert resultado.erros == []
    assert resultado.mensagem == "Arquivo SPED processado"
    assert len(repo.flushes) == 1  # flush final


@pytest.mark.asyncio
async def test_deve_processar_arquivo_completo_com_multiplos_tipos() -> None:
    """Arquivo com 0000 + 0300 + G110 + G125 + C100 deve preencher todos os buffers."""
    caso, repo = _usar_caso_uso()
    linhas = [
        f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|",
        "|0300|BEM001|NOBREAK APC 3000VA|03|85044090||1850.00|",
        "|G110|10000.00|1800.00|01|01|",
        "|G125|BEM001|20260315|IM|1800.00|0|0|0|001|1800.00|",
        (
            "|C100|0|0|FORN001|55|00|1|12345|"
            "35240112345678000195550010000001231000000127"
            "|20260310|20260310|1850.00|0|0|0|1850.00|"
        ),
        "|C170|1|PROD001|85044090|1551|1.000|1850.00|333.00|",
    ]
    arquivo = _montar_arquivo(*linhas)

    resultado = await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA,
            arquivo_bytes=arquivo,
        )
    )

    assert resultado.itens_total == 6
    assert resultado.itens_processados == 6
    assert resultado.erros == []
    assert repo.bens_por_cnpj[CNPJ_TESTE][0].cod_ind_bem == "BEM001"
    assert repo.movs_por_cnpj[CNPJ_TESTE][0].tipo_mov == "IM"
    assert repo.saldos_por_cnpj[CNPJ_TESTE][0].vl_icms == "1800.00"


@pytest.mark.asyncio
async def test_deve_acumular_erros_quando_chave_nfe_possui_dv_invalido() -> None:
    """C100 com DV invalido: parse continua, registro descartado, erro acumulado."""
    caso, _ = _usar_caso_uso()
    chave_invalida = "35240112345678000195550010000001231000000128"  # DV errado
    linhas = [
        f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|",
        (
            "|C100|0|0|FORN001|55|00|1|12345|"
            f"{chave_invalida}|20260310|20260310|1850.00|0|0|0|1850.00|"
        ),
    ]
    arquivo = _montar_arquivo(*linhas)

    resultado = await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA,
            arquivo_bytes=arquivo,
        )
    )

    assert resultado.itens_total == 2  # 0000 e C100 foram parseados
    assert len(resultado.erros) == 1
    assert resultado.erros[0].codigo == "CHAVE_NFE_INVALIDA"
    assert "DV invalido" in resultado.erros[0].mensagem
    assert resultado.mensagem == "Arquivo SPED processado com avisos"


@pytest.mark.asyncio
async def test_deve_rejeitar_arquivo_com_cnpj_divergente_do_request() -> None:
    """Arquivo 0000 com CNPJ diferente do request -> CNPJNaoConfere (aborta)."""
    caso, _ = _usar_caso_uso()
    arquivo = _montar_arquivo("|0000|99999999000199|ISENTO|20260301|20260331|1|SP|")

    with pytest.raises(CNPJNaoConfere) as exc:
        await caso.execute(
            ParsearArquivoSpedComando(
                cnpj=CNPJ_TESTE,
                competencia=COMPETENCIA,
                arquivo_bytes=arquivo,
            )
        )
    assert exc.value.cnpj_arquivo == "99999999000199"
    assert exc.value.cnpj_request == CNPJ_TESTE


@pytest.mark.asyncio
async def test_deve_rejeitar_tipo_de_registro_desconhecido() -> None:
    """Tipo nao mapeado -> SpedRegistroDesconhecido (aborta o arquivo)."""
    caso, _ = _usar_caso_uso()
    arquivo = _montar_arquivo(
        f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|",
        "|X999|campo1|campo2|",
    )

    with pytest.raises(SpedRegistroDesconhecido) as exc:
        await caso.execute(
            ParsearArquivoSpedComando(
                cnpj=CNPJ_TESTE,
                competencia=COMPETENCIA,
                arquivo_bytes=arquivo,
            )
        )
    assert exc.value.tipo == "X999"


@pytest.mark.asyncio
async def test_deve_rejeitar_linha_com_formato_invalido() -> None:
    """Linha com encoding nao-ASCII -> SpedFormatoInvalido."""
    caso, _ = _usar_caso_uso()
    arquivo = BytesIO(b"|0000|" + CNPJ_TESTE.encode() + b"|ISENTO|20260301|20260331|1|SP|\r\n")
    # Adiciona uma linha com caractere fora de ASCII
    arquivo.write(b"|0000|\xe9|20260301|20260331|1|SP|\r\n")  # \xe9 = 'é' em latin-1
    arquivo.seek(0)

    with pytest.raises(SpedFormatoInvalido):
        await caso.execute(
            ParsearArquivoSpedComando(
                cnpj=CNPJ_TESTE,
                competencia=COMPETENCIA,
                arquivo_bytes=arquivo,
            )
        )


@pytest.mark.asyncio
async def test_deve_realizar_flush_multiplos_quando_lote_enche() -> None:
    """Com tamanho_lote=2 e varios G125, o caso de uso deve flushar em chunks."""
    caso, repo = _usar_caso_uso(tamanho_lote=2)
    linhas = [f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|"]
    # 5 G125: enche no 2o, no 4o, depois flush final
    for i in range(5):
        linhas.append(f"|G125|BEM{i:03d}|20260315|IM|1800.00|0|0|0|001|1800.00|")
    arquivo = _montar_arquivo(*linhas)

    resultado = await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA,
            arquivo_bytes=arquivo,
        )
    )

    # Flush disparado quando G125 chega a 2 (linha 2 -> 2), 4 (linha 4 -> 4) + final
    # Total esperado: flush1=2 (G125), flush2=2 (G125), flush3=0000+G125=2
    assert resultado.itens_total == 6
    assert resultado.itens_processados == 6
    assert len(repo.flushes) >= 2  # pelo menos 2 flushes automaticos + 1 final


@pytest.mark.asyncio
async def test_nao_deve_flushar_quando_lote_final_esta_vazio() -> None:
    """Arquivo vazio nao deve gerar flush espurio (alem do final se vazio)."""
    caso, repo = _usar_caso_uso()
    # BytesIO totalmente vazio - sem linhas, sem flush final.
    arquivo = BytesIO(b"")

    resultado = await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA,
            arquivo_bytes=arquivo,
        )
    )

    assert resultado.itens_total == 0
    # Sem linhas -> sem flush
    assert len(repo.flushes) == 0


@pytest.mark.asyncio
async def test_deve_descartar_c100_sem_chave_quando_cod_sit_diferente_de_05() -> None:
    """C100 com chave vazia e COD_SIT=00 (ativo) deve ser descartado com erro."""
    caso, _ = _usar_caso_uso()
    linhas = [
        f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|",
        ("|C100|0|0|FORN001|55|00|1|12345||20260310|20260310|1850.00|0|0|0|1850.00|"),
    ]
    arquivo = _montar_arquivo(*linhas)

    resultado = await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA,
            arquivo_bytes=arquivo,
        )
    )

    assert resultado.itens_total == 2
    codigos = [e.codigo for e in resultado.erros]
    assert "CHAVE_NFE_OBRIGATORIA" in codigos


@pytest.mark.asyncio
async def test_deve_aceitar_c100_sem_chave_quando_cod_sit_05() -> None:
    """C100 com COD_SIT=05 (numeracao inutilizada) e sem chave deve passar."""
    caso, _ = _usar_caso_uso()
    linhas = [
        f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|",
        ("|C100|0|0|FORN001|55|05|1|12346||20260310|20260310|1850.00|0|0|0|1850.00|"),
    ]
    arquivo = _montar_arquivo(*linhas)

    resultado = await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA,
            arquivo_bytes=arquivo,
        )
    )

    assert resultado.itens_total == 2
    assert resultado.erros == []
