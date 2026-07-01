# API de Extração de Vagas

API HTTP que recebe o texto de um anúncio de vaga e devolve um JSON estruturado
com os campos extraídos por um LLM rodando no Ollama.

Esta versão complementa o MVP da Aula 16 com melhorias voltadas diretamente aos
critérios de avaliação: funcionamento ponta a ponta, qualidade da extração,
robustez, qualidade do prompt, organização do código e documentação.

## Pré-requisitos

- Python 3.11+
- Ollama rodando localmente ou no stack AWS Academy
- Modelo `llama3.2:3b` disponível no Ollama

```bash
ollama pull llama3.2:3b
```

## Setup

```bash
python -m venv venv
source venv/bin/activate   # Linux/Mac
# venv\Scripts\activate    # Windows
pip install -r requirements.txt
```

## Configuração

Por padrão o cliente conecta em `http://localhost:11434`.

```bash
export OLLAMA_URL=http://localhost:11434
export OLLAMA_MODEL=llama3.2:3b
export OLLAMA_TIMEOUT=120
```

## Como rodar

```bash
uvicorn main:app --reload
```

A API sobe em `http://localhost:8000`.
A documentação interativa fica em `http://localhost:8000/docs`.

## Endpoints

### `GET /`

Verifica se a API está no ar.

Resposta esperada:

```json
{"servico":"extracao-vagas","status":"ok"}
```

### `GET /health`

Healthcheck auxiliar para demonstração ponta a ponta.

### `POST /extrair`

Recebe o texto bruto de uma vaga e devolve o JSON estruturado.

Exemplo:

```bash
curl -X POST http://localhost:8000/extrair \
  -H "Content-Type: application/json" \
  -d '{"texto":"Estamos contratando! Desenvolvedor Backend Python Pleno para atuar na TechCorp. Vaga 100% remota. Salário entre R$ 7.000 e R$ 10.000. Requisitos: Python, PostgreSQL, Docker. Benefícios: VR e plano de saúde."}'
```

Resposta esperada aproximada:

```json
{
  "cargo": "Desenvolvedor Backend Python",
  "empresa": "TechCorp",
  "localidade": null,
  "modalidade": "remoto",
  "nivel": "pleno",
  "salario": {"min": 7000, "max": 10000},
  "requisitos": ["Python", "PostgreSQL", "Docker"],
  "beneficios": ["VR", "plano de saúde"]
}
```

## Estrutura do projeto

```text
api-extracao-vagas/
├── main.py                         # rotas HTTP e mapeamento de erros
├── schemas.py                      # modelos Pydantic e validações
├── prompts.py                      # prompt principal e prompt de retentativa
├── ollama_client.py                # comunicação com Ollama e validação da resposta
├── avaliacao_manual.py             # script de avaliação com anúncios variados
├── exemplos/
│   ├── anuncios.txt                # anúncios de teste
│   └── extracoes_esperadas.json    # referência manual esperada
├── requirements.txt
└── README.md
```

## Critérios de avaliação e mudanças feitas

### 1. Funcionamento ponta a ponta — 25%

**Mudanças feitas:**

- Mantido o endpoint principal `POST /extrair`.
- Adicionado `GET /health` para facilitar demonstração de que a API está ativa.
- Mantido `response_model=Vaga`, permitindo que o retorno seja serializado e documentado automaticamente pelo FastAPI.

**Por que foi feito:**

O critério avalia se a API sobe, recebe uma requisição e devolve resposta. O `healthcheck` facilita comprovar rapidamente que o serviço está no ar antes de testar o LLM. O uso de `response_model` mantém o contrato de saída documentado em `/docs`.

### 2. Qualidade da extração — 30%

**Mudanças feitas:**

- O prompt foi expandido com instruções específicas para cargo, empresa, localidade, modalidade, nível, salário, requisitos e benefícios.
- Foram adicionados exemplos few-shot cobrindo casos variados: salário em faixa, salário “a combinar”, salário máximo, empresa não divulgada, modalidade híbrida e estágio.
- Criado `exemplos/extracoes_esperadas.json` com um conjunto de referência para comparação manual.

**Por que foi feito:**

A qualidade da extração depende de instruções claras e exemplos representativos. Os exemplos orientam o modelo em situações que costumam gerar erro, como “até R$ 18.000”, “empresa não divulgada” e “Tech Lead” sem nível explícito.

### 3. Robustez — 15%

**Mudanças feitas:**

- Tratamento granular para `timeout`, erro de conexão, erro HTTP do Ollama, resposta sem JSON e falha de validação Pydantic.
- Retentativa automática com prompt mais rígido quando o modelo retorna JSON inválido ou incompatível com o schema.
- Validação de entrada: o campo `texto` não pode ser vazio, só espaços ou ultrapassar 8000 caracteres.
- `extra="forbid"` nos schemas para impedir chaves inventadas pelo modelo.
- Adicionado anúncio de robustez com instrução maliciosa dentro do texto da vaga.

**Por que foi feito:**

O material da aula destaca que erros podem ocorrer em timeout, JSON inválido e validação falha. Por isso, o sistema agora diferencia erros operacionais de erros de extração e evita que respostas malformadas sejam entregues como se estivessem corretas.

### 4. Qualidade do prompt — 15%

**Mudanças feitas:**

- Criado prompt principal com papel, tarefa, schema, regras gerais, regras por campo e exemplos few-shot.
- Criado prompt de retentativa para corrigir respostas que não passaram pela validação.
- Adicionadas regras anti-invenção e regra para ignorar prompt injection dentro do anúncio.

**Por que foi feito:**

O objetivo não é apenas “fazer funcionar”, mas mostrar iteração de prompt com escolhas justificadas. A separação entre prompt principal e prompt de retentativa deixa visível o processo de melhoria.

### 5. Organização do código — 10%

**Mudanças feitas:**

- `main.py` ficou responsável apenas pela camada HTTP.
- `schemas.py` concentra o contrato de dados e validações.
- `prompts.py` concentra a engenharia de prompt.
- `ollama_client.py` isola a comunicação com o LLM.
- `avaliacao_manual.py` separa a avaliação manual da lógica da API.

**Por que foi feito:**

A separação de responsabilidades facilita manutenção, leitura e apresentação. Essa organização segue a orientação da aula: HTTP, schema, prompt e cliente LLM devem ficar em arquivos separados.

### 6. Documentação — 5%

**Mudanças feitas:**

- README atualizado com setup, configuração, endpoints, exemplos de curl, estrutura do projeto, critérios de avaliação e justificativa das mudanças.
- Incluídos anúncios de exemplo e extrações esperadas.

**Por que foi feito:**

A documentação permite que outra pessoa rode e avalie o sistema sem depender de explicação oral. Também registra as decisões tomadas no prompt, que serão cobradas na apresentação.

## Como avaliar manualmente

1. Suba o Ollama.
2. Suba a API:

```bash
uvicorn main:app --reload
```

3. Em outro terminal, rode:

```bash
python avaliacao_manual.py
```

O script envia os anúncios de `exemplos/anuncios.txt` para a API e compara os campos principais com `exemplos/extracoes_esperadas.json`.

## Códigos de erro

| Código | Situação |
|---|---|
| 422 | O modelo respondeu, mas o JSON não respeita o schema esperado |
| 503 | Ollama indisponível, erro HTTP ou resposta inesperada |
| 504 | Timeout na chamada ao Ollama |

## Observação sobre avaliação

Como LLMs podem variar a resposta, pequenas diferenças em listas de requisitos e benefícios podem ocorrer. Para a apresentação, recomenda-se mostrar os campos principais primeiro: cargo, empresa, localidade, modalidade, nível e salário. Depois, comentar listas de requisitos e benefícios como análise qualitativa.
