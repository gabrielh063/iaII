"""Schemas Pydantic da API de extração de vagas.

Este arquivo é a fonte da verdade do formato devolvido pela API. A validação
Pydantic garante que o JSON produzido pelo LLM respeite o contrato esperado
pela aplicação antes de ser enviado ao cliente HTTP.
"""
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator


class Modalidade(str, Enum):
    """Modalidade de trabalho declarada na vaga."""

    REMOTO = "remoto"
    HIBRIDO = "hibrido"
    PRESENCIAL = "presencial"


class Nivel(str, Enum):
    """Nível de senioridade declarado na vaga."""

    ESTAGIO = "estagio"
    JUNIOR = "junior"
    PLENO = "pleno"
    SENIOR = "senior"


class Salario(BaseModel):
    """Faixa salarial extraída do anúncio.

    Exemplos:
    - "R$ 7.000 a R$ 10.000" -> min=7000, max=10000
    - "até R$ 18.000" -> min=None, max=18000
    - "bolsa R$ 2.200" -> min=2200, max=2200
    """

    model_config = ConfigDict(extra="forbid")

    min: Optional[float] = None
    max: Optional[float] = None

    @model_validator(mode="after")
    def validar_faixa(self):
        """Garante que a faixa não fique invertida quando os dois valores existem."""
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("salario.min não pode ser maior que salario.max")
        return self


class Vaga(BaseModel):
    """Estrutura final extraída de um anúncio de vaga.

    Campos opcionais devem vir como None quando não forem declarados no texto.
    Inferir informação não escrita é considerado erro de extração.
    """

    model_config = ConfigDict(extra="forbid")

    cargo: str = Field(..., min_length=2, description="Cargo/título da vaga")
    empresa: Optional[str] = None
    localidade: Optional[str] = None
    modalidade: Modalidade
    nivel: Optional[Nivel] = None
    salario: Optional[Salario] = None
    requisitos: List[str] = Field(default_factory=list)
    beneficios: List[str] = Field(default_factory=list)

    @field_validator("cargo")
    @classmethod
    def cargo_nao_vazio(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("cargo não pode ser vazio")
        return valor

    @field_validator("empresa", "localidade", mode="before")
    @classmethod
    def limpar_string_opcional(cls, valor):
        """Converte strings vazias e marcadores de ausência em None."""
        if valor is None:
            return None
        if isinstance(valor, str):
            limpo = valor.strip()
            if not limpo or limpo.lower() in {
                "não informado",
                "nao informado",
                "não divulgada",
                "nao divulgada",
                "não divulgado",
                "nao divulgado",
                "a combinar",
                "n/a",
                "null",
            }:
                return None
            return limpo
        return valor

    @field_validator("requisitos", "beneficios", mode="before")
    @classmethod
    def lista_segura(cls, valor):
        """Garante listas mesmo quando o modelo retorna None."""
        if valor is None:
            return []
        return valor

    @field_validator("requisitos", "beneficios")
    @classmethod
    def limpar_itens_lista(cls, valores: List[str]) -> List[str]:
        """Remove itens vazios e duplicados preservando a ordem."""
        vistos = set()
        saida = []
        for item in valores:
            if not isinstance(item, str):
                continue
            limpo = item.strip()
            chave = limpo.lower()
            if limpo and chave not in vistos:
                saida.append(limpo)
                vistos.add(chave)
        return saida

    @model_validator(mode="after")
    def salario_vazio_vira_none(self):
        """Evita retornar {min:null, max:null}; nesses casos o salário é None."""
        if self.salario and self.salario.min is None and self.salario.max is None:
            self.salario = None
        return self


class RequestExtracao(BaseModel):
    """Corpo do POST /extrair."""

    texto: str = Field(
        ...,
        min_length=1,
        max_length=8000,
        description="Texto bruto do anúncio",
    )

    @field_validator("texto")
    @classmethod
    def texto_nao_pode_ser_branco(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("texto não pode ser vazio ou conter apenas espaços")
        return valor
