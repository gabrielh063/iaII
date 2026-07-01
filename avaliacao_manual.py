"""Script simples para avaliar manualmente a API com um conjunto de anúncios.

Uso:
    1. Suba a API: uvicorn main:app --reload
    2. Em outro terminal: python avaliacao_manual.py

O script não substitui uma métrica formal, mas ajuda a mostrar na entrega que
houve avaliação com anúncios variados e uma referência esperada.
"""
import json
from pathlib import Path
from typing import Dict, List

import requests

API_URL = "http://localhost:8000/extrair"
BASE = Path(__file__).parent
ANUNCIOS = BASE / "exemplos" / "anuncios.txt"
ESPERADOS = BASE / "exemplos" / "extracoes_esperadas.json"


def carregar_anuncios() -> List[str]:
    bruto = ANUNCIOS.read_text(encoding="utf-8")
    blocos = []
    atual = []
    for linha in bruto.splitlines():
        if linha.startswith("=== ANÚNCIO"):
            if atual:
                blocos.append("\n".join(atual).strip())
                atual = []
            continue
        if linha.strip():
            atual.append(linha)
    if atual:
        blocos.append("\n".join(atual).strip())
    return blocos


def normalizar(valor):
    if isinstance(valor, str):
        return valor.strip().lower()
    if isinstance(valor, list):
        return sorted(str(v).strip().lower() for v in valor)
    if isinstance(valor, dict):
        return {k: normalizar(v) for k, v in valor.items()}
    return valor


def comparar(esperado: Dict, obtido: Dict) -> Dict[str, bool]:
    campos = ["cargo", "empresa", "localidade", "modalidade", "nivel", "salario"]
    return {campo: normalizar(esperado.get(campo)) == normalizar(obtido.get(campo)) for campo in campos}


def main():
    anuncios = carregar_anuncios()
    esperados = json.loads(ESPERADOS.read_text(encoding="utf-8"))

    acertos = 0
    total = 0
    for i, anuncio in enumerate(anuncios, start=1):
        resp = requests.post(API_URL, json={"texto": anuncio}, timeout=180)
        print(f"\nANÚNCIO {i} - HTTP {resp.status_code}")
        if resp.status_code != 200:
            print(resp.text)
            continue

        obtido = resp.json()
        resultado = comparar(esperados[i - 1], obtido)
        for campo, ok in resultado.items():
            total += 1
            acertos += int(ok)
            print(f"  {campo:12}: {'OK' if ok else 'DIVERGENTE'}")
        print("  JSON obtido:", json.dumps(obtido, ensure_ascii=False))

    print(f"\nAcerto dos campos principais: {acertos}/{total} = {(acertos / total * 100) if total else 0:.1f}%")


if __name__ == "__main__":
    main()
