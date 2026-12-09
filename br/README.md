# PaperOrchestra BR — Research Studio

Interface experimental em português, baseada no PaperOrchestra do Google Cloud AI Research (Apache 2.0). O motor original permanece intacto.

## Instalação local (Python 3.11)

```bash
git clone https://github.com/sosthenis/paper-orchestra.git
cd paper-orchestra
conda create -n paper_orchestra python=3.11 -y
conda activate paper_orchestra
pip install -r requirements.txt
```

Instale também uma distribuição LaTeX compatível com o template escolhido, conforme as exigências do motor original.

Crie um arquivo `.env` na raiz, usando apenas as credenciais necessárias:

```dotenv
GEMINI_API_KEY=
OPENAI_API_KEY=
SEMANTIC_SCHOLAR_API_KEY=
VERTEX_AI_PROJECT=
VERTEX_AI_LOCATION=
```

Não faça commit de credenciais. Assinaturas ChatGPT não incluem necessariamente créditos de API.

```bash
streamlit run br/app.py --server.address 127.0.0.1
```

Abra http://localhost:8501.

## Versão inicial

- Interface em português, seleção de modelos e templates existentes.
- Integração com CLI original para materiais de pesquisa e figuras fornecidas.
- Busca Crossref independente e verificação de DOI.
- Download de PDF e pacote LaTeX quando produzidos pelo motor.
- Geração de código de gráficos desativada nesta interface.
- Arquivos de execução temporários; faça download antes de encerrar a sessão.

## Segurança e validação

Protótipo local, não validado de ponta a ponta. Execute em ambiente isolado. O motor pode enviar conteúdo aos provedores de IA e bibliografia; não use dados sigilosos. Não exponha publicamente sem autenticação, isolamento de processos, quotas e revisão de segurança. Não confunda DOI registrado com evidência de uma afirmação. Revise referências, métodos e conclusões. A preferência de idioma não garante saída em português.

## Roadmap (não implementado)

ABNT/UFC, exportação DOCX, OpenAlex/SciELO, integração de resultados bibliográficos ao motor, rastreabilidade por afirmação, testes de integração e implantação autenticada.

## Créditos

PaperOrchestra: Yiwen Song, Yale Song, Tomas Pfister e Jinsung Yoon. arXiv:2604.05018. Consulte LICENSE e README.md na raiz.

design by @sosthenislt
