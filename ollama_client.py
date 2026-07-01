"""Cliente para o servidor Ollama.

Este módulo isola a chamada ao LLM. A API HTTP não conhece detalhes de prompt,
payload ou validação: ela apenas chama extrair_vaga() e recebe uma Vaga validada
ou uma exceção específica.
"""
import json
import os
import re
from typing import Any, Dict

import requests
from pydantic import ValidationError

from prompts import montar_prompt, montar_prompt_retentativa
from schemas import Vaga


OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
MODELO = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
TIMEOUT_SEGUNDOS = int(os.getenv("OLLAMA_TIMEOUT", "120"))
MAX_TENTATIVAS_VALIDACAO = 2


class ErroExtracao(Exception):
    """Erro base de extração."""

    status_code = 500


class ErroTimeoutOllama(ErroExtracao):
    """O Ollama demorou mais que o limite configurado."""

    status_code = 504


class ErroConexaoOllama(ErroExtracao):
    """Não foi possível conectar ao Ollama."""

    status_code = 503


class ErroRespostaOllama(ErroExtracao):
    """O Ollama respondeu com HTTP inválido ou payload inesperado."""

    status_code = 503


class ErroRespostaModelo(ErroExtracao):
    """O modelo respondeu, mas o JSON não respeita o schema Vaga."""

    status_code = 422


def _payload(prompt: str) -> Dict[str, Any]:
    """Monta o payload enviado ao endpoint /api/generate do Ollama."""
    return {
        "model": MODELO,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            # Temperatura baixa melhora consistência em tarefas de extração.
            "temperature": 0.1,
            "top_p": 0.9,
        },
    }


def _chamar_ollama(prompt: str) -> str:
    """Envia o prompt ao Ollama e retorna o campo response como texto."""
    try:
        resposta = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json=_payload(prompt),
            timeout=TIMEOUT_SEGUNDOS,
        )
        resposta.raise_for_status()
    except requests.Timeout as e:
        raise ErroTimeoutOllama(
            f"Tempo limite ao chamar Ollama após {TIMEOUT_SEGUNDOS}s."
        ) from e
    except requests.ConnectionError as e:
        raise ErroConexaoOllama(
            f"Não foi possível conectar ao Ollama em {OLLAMA_URL}."
        ) from e
    except requests.HTTPError as e:
        status = getattr(e.response, "status_code", "desconhecido")
        raise ErroRespostaOllama(f"Ollama retornou erro HTTP {status}.") from e
    except requests.RequestException as e:
        raise ErroRespostaOllama(f"Falha inesperada ao chamar Ollama: {e}") from e

    try:
        dados = resposta.json()
    except ValueError as e:
        raise ErroRespostaOllama("Ollama retornou resposta que não é JSON.") from e

    json_cru = dados.get("response")
    if not isinstance(json_cru, str) or not json_cru.strip():
        raise ErroRespostaOllama("Resposta do Ollama não contém campo 'response' válido.")
    return json_cru.strip()


def _extrair_objeto_json(texto: str) -> Dict[str, Any]:
    """Converte a resposta do modelo em dict.

    Mesmo usando format='json', alguns modelos pequenos podem devolver espaços,
    quebras de linha ou texto residual. A função tenta primeiro carregar o texto
    completo; se falhar, procura o primeiro bloco {...}.
    """
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", texto, flags=re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))


def _validar_resposta_modelo(json_cru: str) -> Vaga:
    """Valida a resposta bruta do LLM contra o schema Pydantic."""
    try:
        objeto = _extrair_objeto_json(json_cru)
        return Vaga.model_validate(objeto)
    except (json.JSONDecodeError, ValidationError, ValueError) as e:
        raise ErroRespostaModelo(
            f"Modelo retornou JSON inválido ou incompatível com o schema Vaga: {e}"
        ) from e


def extrair_vaga(texto: str) -> Vaga:
    """Recebe o texto de um anúncio e devolve uma Vaga validada.

    Estratégia:
    1. Executa o prompt principal, com exemplos few-shot.
    2. Valida a resposta com Pydantic.
    3. Se o JSON vier malformado ou fora do schema, retenta uma vez com prompt
       mais estrito, sem mascarar erros reais de comunicação com o Ollama.
    """
    prompt = montar_prompt(texto)
    ultimo_erro: ErroRespostaModelo | None = None

    for tentativa in range(1, MAX_TENTATIVAS_VALIDACAO + 1):
        json_cru = _chamar_ollama(prompt)
        try:
            return _validar_resposta_modelo(json_cru)
        except ErroRespostaModelo as e:
            ultimo_erro = e
            if tentativa >= MAX_TENTATIVAS_VALIDACAO:
                break
            prompt = montar_prompt_retentativa(texto, str(e))

    raise ultimo_erro or ErroRespostaModelo("Não foi possível validar a resposta do modelo.")
