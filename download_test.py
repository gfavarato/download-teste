"""Testa o download dos arquivos de teste do GitHub, usando o proxy da maquina."""

import argparse
import base64
import datetime
import os
import subprocess
import sys
import time

OWNER = "gfavarato"
REPO = "download-teste"
BRANCH = "main"
BASE_URL = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/refs/heads/{BRANCH}/"
PASTA_PADRAO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads_teste")
LOG_PADRAO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "download_test.log")

EXTENSOES = [
    ".exe", ".msi", ".msp", ".msix", ".msixbundle", ".com", ".scr", ".pif",
    ".bat", ".cmd", ".ps1", ".psm1", ".psd1", ".vbs", ".vbe", ".js", ".jse",
    ".wsf", ".wsh", ".hta", ".cpl", ".reg", ".lnk", ".scf", ".jar", ".chm",
    ".iso", ".img", ".vhd", ".vhdx",
]
ARQUIVOS = [f"teste{ext}" for ext in EXTENSOES] + ["teste.sh"]

CONTEUDO_SH = b'#!/bin/bash\necho "Teste de download"\n'


def conteudo_esperado(nome):
    if nome == "teste.sh":
        return CONTEUDO_SH
    return f"Arquivo de teste: {nome}\n".encode("utf-8")


# Usa o Invoke-WebRequest do Windows: o proxy exige NTLM e as credenciais do usuario logado sao usadas automaticamente.
POWERSHELL_BAIXAR = """
$ProgressPreference = 'SilentlyContinue'
$ErrorActionPreference = 'Stop'
$params = @{
    Uri = $env:DL_URL
    OutFile = $env:DL_DESTINO
    UseBasicParsing = $true
    TimeoutSec = [int]$env:DL_TIMEOUT
}
if ($env:DL_PROXY) {
    $params.Proxy = $env:DL_PROXY
    $params.ProxyUseDefaultCredentials = $true
}
try {
    Invoke-WebRequest @params | Out-Null
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
"""


def baixar_com_powershell(url, destino, proxy, timeout):
    env = dict(os.environ, DL_URL=url, DL_DESTINO=destino, DL_TIMEOUT=str(timeout), DL_PROXY=proxy or "")
    codigo = base64.b64encode(POWERSHELL_BAIXAR.encode("utf-16-le")).decode("ascii")
    return subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-OutputFormat", "Text", "-EncodedCommand", codigo],
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
    )


def testar_download(nome, pasta, proxy, timeout):
    url = BASE_URL + nome
    caminho = os.path.join(pasta, nome)
    esperado = conteudo_esperado(nome)

    if os.path.exists(caminho):
        os.remove(caminho)

    resultado = baixar_com_powershell(url, caminho, proxy, timeout)
    if resultado.returncode != 0:
        linhas = resultado.stderr.strip().splitlines() or ["erro desconhecido"]
        return "FALHOU", linhas[-1]

    try:
        with open(caminho, "rb") as f:
            gravado = f.read()
    except OSError:
        return "FALHOU", "arquivo nao foi salvo (antivirus?)"

    if gravado != esperado:
        return "FALHOU", "conteudo diferente do esperado (resposta pode ter sido substituida pelo proxy)"
    return "OK", f"{len(gravado)} bytes"


def registrar(texto, arquivo_log, so_log=False):
    agora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if not so_log:
        print(texto)
    with open(arquivo_log, "a", encoding="utf-8") as f:
        f.write(f"[{agora}] {texto}\n")


def main():
    parser = argparse.ArgumentParser(description="Testa o download dos arquivos de teste do GitHub.")
    parser.add_argument("--proxy", help="URL do proxy, ex.: http://proxy:8080 (padrao: proxy do sistema)")
    parser.add_argument("--timeout", type=int, default=30, help="timeout em segundos por arquivo (padrao: 30)")
    parser.add_argument("--pasta", default=PASTA_PADRAO, help="pasta onde os arquivos serao salvos")
    parser.add_argument("--log", default=LOG_PADRAO, help="arquivo de log, gravado linha a linha (padrao: download_test.log ao lado do script)")
    args = parser.parse_args()

    pasta = os.path.abspath(args.pasta)
    arquivo_log = os.path.abspath(args.log)
    os.makedirs(pasta, exist_ok=True)

    registrar("=" * 60, arquivo_log, so_log=True)
    registrar(f"Inicio do teste. Proxy: {args.proxy or 'padrao do sistema'}", arquivo_log)
    registrar(f"Origem: {BASE_URL}", arquivo_log)
    registrar(f"Pasta de destino: {pasta}", arquivo_log)

    resultados = []
    for nome in ARQUIVOS:
        registrar(f"INICIO   {nome}", arquivo_log, so_log=True)
        inicio = time.monotonic()
        situacao, detalhe = testar_download(nome, pasta, args.proxy, args.timeout)
        duracao = time.monotonic() - inicio
        resultados.append((nome, situacao, detalhe))
        registrar(f"{situacao:<6} {nome:<16} {detalhe} (duracao {duracao:.1f}s)", arquivo_log)

    ok = sum(1 for _, situacao, _ in resultados if situacao == "OK")
    registrar(f"Resumo: {ok} OK, {len(resultados) - ok} falharam de {len(resultados)}", arquivo_log)
    registrar("Fim do teste.", arquivo_log, so_log=True)
    return 0 if ok == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
