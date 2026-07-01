"""API HTTP da extração de vagas.

Sobe com:
    uvicorn main:app --reload

Documentação interativa:
    http://localhost:8000/docs
"""
from fastapi import FastAPI, HTTPException

from ollama_client import ErroExtracao, extrair_vaga
from schemas import RequestExtracao, Vaga


app = FastAPI(
    title="API de Extração de Vagas",
    description="Extrai campos estruturados de anúncios de vagas usando LLM local via Ollama.",
    version="1.0.0",
)


@app.get("/")
def raiz():
    """Endpoint simples para verificar se o serviço está no ar."""
    return {"servico": "extracao-vagas", "status": "ok"}


@app.get("/health")
def healthcheck():
    """Healthcheck usado para demonstração ponta a ponta."""
    return {
        "api": "ok",
        "descricao": "API disponível. Use POST /extrair para processar anúncios.",
    }


@app.post("/extrair", response_model=Vaga)
def extrair(pedido: RequestExtracao) -> Vaga:
    """Recebe o texto de um anúncio e devolve a vaga estruturada.

    Códigos de erro principais:
    - 422: o modelo respondeu, mas a estrutura não passou no schema.
    - 503: Ollama indisponível ou resposta HTTP inválida.
    - 504: timeout na chamada ao Ollama.
    """
    try:
        return extrair_vaga(pedido.texto)
    except ErroExtracao as e:
        raise HTTPException(status_code=e.status_code, detail=str(e)) from e
