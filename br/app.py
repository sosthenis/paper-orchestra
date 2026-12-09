"""PaperOrchestra BR: interface local e independente do pipeline original."""
from pathlib import Path
from datetime import datetime
import os
import sys
import tempfile
import subprocess
import zipfile
import io
import json
import re
import hmac
import threading
import time

import requests
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
st.set_page_config(page_title="PaperOrchestra BR", page_icon="📚", layout="wide")
st.title("PaperOrchestra BR | Research Studio")
st.caption("Produção científica assistida por IA • Base Google Research • design by @sosthenislt")
# Hosted deployments fail closed; only a deliberately configured local run bypasses login.
HOSTED = os.getenv("PAPERBR_HOSTED") == "1" or bool(os.getenv("RENDER"))
@st.cache_resource
def server_guard():
    return {"lock": threading.Lock(), "attempts": [], "runs": [], "active": False}

guard = server_guard()
if HOSTED:
    secret = os.getenv("PAPERBR_ACCESS_TOKEN", "")
    if len(secret) < 32:
        st.error("Acesso bloqueado. Administrador: configure PAPERBR_ACCESS_TOKEN (32 ou mais caracteres aleatórios).")
        st.stop()
    if not st.session_state.get("paperbr_authenticated"):
        with st.form("access"):
            entered = st.text_input("Chave de acesso", type="password")
            login = st.form_submit_button("Entrar")
        if login:
            now = time.monotonic()
            with guard["lock"]:
                guard["attempts"] = [t for t in guard["attempts"] if now - t < 60]
                allowed = len(guard["attempts"]) < 10
                if allowed:
                    guard["attempts"].append(now)
            if not allowed:
                st.error("Limite temporário de tentativas atingido.")
            elif hmac.compare_digest(entered.encode(), secret.encode()):
                st.session_state.paperbr_authenticated = True
                st.rerun()
            else:
                st.error("Chave inválida.")
        st.stop()
    if st.sidebar.button("Sair"):
        st.session_state.clear()
        st.rerun()
GENERATION_ENABLED = not HOSTED or os.getenv("PAPERBR_ENABLE_GENERATION") == "1"
st.warning("Uso restrito. Não envie dados sigilosos ou pessoais às APIs. Revise todas as afirmações, referências e resultados.")
if not GENERATION_ENABLED:
    st.info("Geração desativada pelo administrador. Pesquisa e auditoria bibliográfica disponíveis após autenticação.")

def reserve_run():
    now = time.monotonic()
    with guard["lock"]:
        guard["runs"] = [t for t in guard["runs"] if now - t < 86400]
        if guard["active"] or len(guard["runs"]) >= 2:
            return False
        guard["runs"].append(now)
        guard["active"] = True
        return True

def release_run():
    with guard["lock"]:
        guard["active"] = False

tabs = st.tabs(["Manuscrito", "Pesquisa bibliográfica", "Auditoria DOI", "Orientações"])
with st.sidebar:
    st.header("Configuração")
    writer = st.text_input("Modelo de redação", os.getenv("PAPERBR_WRITER_MODEL", "gemini-3.1-pro-preview"), disabled=HOSTED)
    reflection = st.text_input("Modelo de revisão", os.getenv("PAPERBR_REFLECTION_MODEL", "gemini-3.1-pro-preview"), disabled=HOSTED)
    templates = sorted(p.name for p in (ROOT / "templates").iterdir() if p.is_dir() and not p.name.startswith("."))
    template = st.selectbox("Template LaTeX disponível", templates)
    cutoff = st.text_input("Limite da literatura (AAAA-MM)", datetime.now().strftime("%Y-%m"))
    st.caption("Credenciais lidas do arquivo .env local. Não são exibidas nem salvas no Git.")
    st.write("Gemini / Vertex:", "configurado" if os.getenv("GEMINI_API_KEY") or (os.getenv("VERTEX_AI_PROJECT") and os.getenv("VERTEX_AI_LOCATION")) else "não configurado")
    st.write("OpenAI:", "configurado" if os.getenv("OPENAI_API_KEY") else "não configurado")
    st.write("Semantic Scholar:", "configurado" if os.getenv("SEMANTIC_SCHOLAR_API_KEY") else "não configurado")
with st.sidebar:
    if st.button("Verificar conexão Gemini (sem gerar texto)"):
        key = os.getenv("GEMINI_API_KEY", "")
        if not key:
            st.error("GEMINI_API_KEY ausente.")
        else:
            try:
                # Metadata only: no manuscript data or generation request.
                model_id = writer.removeprefix("models/")
                if not re.fullmatch(r"[A-Za-z0-9._-]+", model_id):
                    st.error("Identificador de modelo inválido.")
                else:
                    resp = requests.get(
                        "https://generativelanguage.googleapis.com/v1beta/models/" + model_id,
                        headers={"x-goog-api-key": key}, timeout=15,
                    )
                    if resp.ok:
                        methods = resp.json().get("supportedGenerationMethods", [])
                        if "generateContent" in methods:
                            st.success("Modelo localizado e API respondeu (HTTP 200). Suporte a generateContent anunciado.")
                        else:
                            st.warning("Modelo localizado, mas geração de conteúdo não confirmada.")
                    else:
                        st.error(f"API Gemini retornou HTTP {resp.status_code}.")
                        if resp.status_code in (400, 401, 403):
                            st.caption("Confira chave, permissões, região e restrições.")
                        elif resp.status_code == 404:
                            st.caption("Modelo indisponível para esta API. Confira os modelos disponíveis no AI Studio.")
                        elif resp.status_code == 429:
                            st.caption("Confira quota e faturamento.")
            except (requests.RequestException, ValueError):
                st.error("Não foi possível consultar a API Gemini.")
with st.sidebar:
    st.caption("Teste opcional: envia somente uma instrução sintética à API. Pode consumir uma pequena quantidade de créditos.")
    if st.button("Testar geração Gemini (resposta curta)"):
        key = os.getenv("GEMINI_API_KEY", "")
        model_id = writer.removeprefix("models/")
        if not key or not re.fullmatch(r"[A-Za-z0-9._-]+", model_id):
            st.error("Chave ou modelo não configurado corretamente.")
        else:
            try:
                response = requests.post(
                    "https://generativelanguage.googleapis.com/v1beta/models/" + model_id + ":generateContent",
                    headers={"x-goog-api-key": key},
                    json={"contents": [{"parts": [{"text": "Responda apenas OK."}]}],
                          "generationConfig": {"maxOutputTokens": 32}},
                    timeout=30,
                )
                if response.ok:
                    candidates = response.json().get("candidates", [])
                    parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
                    generated = any(p.get("text", "").strip() and not p.get("thought", False) for p in parts)
                    if generated:
                        st.success("Geração de texto Gemini confirmada (HTTP 200).")
                    else:
                        st.warning("HTTP 200, mas nenhum texto final retornado. Teste inconclusivo.")
                else:
                    st.error(f"Falha de geração Gemini: HTTP {response.status_code}.")
                    if response.status_code == 429:
                        st.caption("Verifique quotas e faturamento.")
                    elif response.status_code in (400, 401, 403):
                        st.caption("Verifique configuração, credencial e permissões.")
                    elif response.status_code == 404:
                        st.caption("Modelo indisponível.")
            except (requests.RequestException, ValueError, TypeError, KeyError):
                st.error("Teste de geração inconclusivo: falha de comunicação ou resposta inesperada.")
with tabs[0]:
    st.subheader("Material de pesquisa")
    st.caption("Versão 0.3.1 — diagnóstico Gemini corrigido")
    with st.form("paper"):
        title = st.text_input("Título provisório")
        language = st.selectbox("Idioma solicitado", ["Português (Brasil)", "Inglês"])
        idea = st.text_area("Problema, hipótese, objetivos e metodologia", height=220)
        log = st.text_area("Resultados reais, dados, limitações e registros experimentais", height=220)
        figures = st.file_uploader("Figuras existentes (opcional)", type=["png","jpg","jpeg","pdf"], accept_multiple_files=True)
        confirmed = st.checkbox("Autorizo o envio dos materiais aos provedores configurados e reconheço a necessidade de revisão humana.")
        submit = st.form_submit_button("Gerar manuscrito", type="primary", disabled=not GENERATION_ENABLED)
    if submit:
        if not GENERATION_ENABLED:
            st.error("Geração desativada.")
        elif len(title) > 500 or len(idea) + len(log) > 100000 or sum(f.size for f in (figures or [])) > 20000000:
            st.error("Limite de material excedido (100 mil caracteres e 20 MB de figuras).")
        elif not all([title.strip(), idea.strip(), log.strip(), writer.strip(), reflection.strip(), template, confirmed]):
            st.error("Preencha os campos e confirme o consentimento.")
        elif not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", cutoff):
            st.error("Informe a data no formato AAAA-MM.")
        elif not (os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY") or (os.getenv("VERTEX_AI_PROJECT") and os.getenv("VERTEX_AI_LOCATION"))):
            st.error("Configure as credenciais no arquivo .env.")
        else:
            st.session_state.pop("paper_zip", None)
            st.session_state.pop("paper_pdf", None)
            with tempfile.TemporaryDirectory(prefix="paperbr_") as tmp:
                run = Path(tmp)
                raw = run / "raw"
                raw.mkdir()
                (raw / "figures").mkdir()
                instructions = f"# {title}\n\nIdioma solicitado: {language}. Não inventar resultados ou referências. Indicar lacunas de evidência.\n\n"
                (raw / "idea_sparse.md").write_text(instructions + idea, encoding="utf-8")
                (raw / "experimental_log.md").write_text(log, encoding="utf-8")
                figure_info = []
                for idx, item in enumerate(figures or []):
                    suffix = Path(item.name).suffix.lower()
                    if suffix in {".png", ".jpg", ".jpeg", ".pdf"}:
                        name = f"figura_{idx+1}{suffix if suffix != '.jpeg' else '.jpg'}"
                        (raw / "figures" / name).write_bytes(item.getvalue())
                        figure_info.append({"name": name, "caption": f"Figura {idx+1} fornecida pelo pesquisador; legenda a validar."})
                (raw / "figures" / "info.json").write_text(json.dumps(figure_info, ensure_ascii=False), encoding="utf-8")
                out = run / "output"
                cmd = [sys.executable, str(ROOT / "paper_writing_cli.py"),
                       "--raw_materials_dir", str(raw), "--output_dir", str(out),
                       "--latex_template_dir", str(ROOT / "templates" / template),
                       "--writer_model_name", writer, "--reflection_model_name", reflection,
                       "--research_cutoff", cutoff, "--use_plotting", "false"]
                try:
                    if not reserve_run():
                        st.error("Limite de execução atingido: uma simultânea e duas por 24h por processo.")
                        st.stop()
                    try:
                        child_env = {k: v for k, v in os.environ.items() if k != "PAPERBR_ACCESS_TOKEN"}
                        with st.spinner("Pipeline científico em execução. Mantenha a sessão aberta."):
                            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800, env=child_env)
                    finally:
                        release_run()
                    pdf = out / "final_paper.pdf"
                    source = out / "latex_writeup"
                    refined = out / "content_refinement_workdir"
                    final_tex = refined / "final_refined_paper.tex"
                    draft = source / "raw_draft_paper.tex"
                    # The upstream CLI may exit 0 after the engine returns False.
                    # Require actual manuscript and PDF, not just template assets.
                    pdf_ok = pdf.is_file() and pdf.stat().st_size > 5
                    if pdf_ok:
                        with pdf.open("rb") as handle:
                            pdf_ok = handle.read(5) == b"%PDF-"
                    tex_ok = final_tex.is_file() and final_tex.stat().st_size > 0
                    if not tex_ok and (refined / "main.tex").is_file():
                        final_tex = refined / "main.tex"
                        tex_ok = final_tex.stat().st_size > 0
                    if proc.returncode or not (pdf_ok and tex_ok):
                        st.error("Geração incompleta: o motor não entregou um manuscrito final e PDF válidos.")
                        status = {
                            "Código de saída": proc.returncode,
                            "Estrutura": (out / "outline.json").is_file(),
                            "Revisão bibliográfica": (out / "literature_agent_output" / "citation_map.json").is_file(),
                            "Rascunho": draft.is_file(),
                            "LaTeX final": tex_ok,
                            "PDF final": pdf_ok,
                        }
                        st.json(status)
                        # Report only known error categories, never raw provider logs,
                        # research content, credentials or exception payloads.
                        log_text = (proc.stdout + "\n" + proc.stderr).lower()
                        patterns = [
                            ("Credencial rejeitada ou autorização insuficiente", r"api_key_invalid|invalid api key|incorrect api key|unauthenticated|permission_denied|\b401\b|\b403\b"),
                            ("Quota ou limite de requisições", r"resource_exhausted|rate.limit|insufficient_quota|\b429\b"),
                            ("Modelo/recurso não localizado", r"model_not_found|model.*not found|not_found|\b404\b"),
                            ("Erro de compilação LaTeX", r"latex error|emergency stop|fatal error occurred|latexmk: errors"),
                            ("Arquivo exigido não encontrado", r"filenotfounderror|no such file or directory"),
                            ("Possível limite de memória", r"memoryerror|out of memory|oom.kill"),
                            ("Falha de comunicação ou indisponibilidade", r"service_unavailable|connectionerror|timeout|\b503\b"),
                        ]
                        hints = [label for label, pattern in patterns if re.search(pattern, log_text)]
                        st.write("Indícios automáticos (não confirmam a causa):", "; ".join(hints) if hints else "Nenhuma categoria reconhecida.")
                        print("PaperBR incomplete:", status, "categories:", hints, flush=True)
                        if draft.is_file() and draft.stat().st_size:
                            st.download_button("Baixar rascunho parcial (não validado)", draft.read_bytes(), "rascunho_parcial.tex", "text/plain")
                    else:
                        archive = io.BytesIO()
                        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
                            assets = refined if refined.is_dir() else source
                            for f in assets.rglob("*"):
                                if f.is_file() and not f.is_symlink() and f.suffix.lower() in {".tex", ".bib", ".sty", ".bst", ".cls", ".png", ".jpg", ".jpeg", ".pdf", ".eps"} and f.name not in {"template.tex", "raw_draft_paper.tex", "main.tex", "final_refined_paper.tex"}:
                                    z.write(f, "latex/" + f.relative_to(assets).as_posix())
                            z.write(final_tex, "latex/main.tex")
                            z.write(pdf, "final_paper.pdf")
                        st.session_state.paper_pdf = pdf.read_bytes()
                        st.session_state.paper_zip = archive.getvalue()
                        st.success("Manuscrito e PDF gerados. Revisão científica obrigatória.")
                except subprocess.TimeoutExpired:
                    st.error("Tempo limite excedido (30 minutos).")
                except OSError:
                    st.error("Não foi possível executar o pipeline local.")
    if "paper_pdf" in st.session_state:
        st.download_button("Baixar PDF", st.session_state.paper_pdf, "artigo.pdf", "application/pdf")
    if "paper_zip" in st.session_state:
        st.download_button("Baixar pacote LaTeX", st.session_state.paper_zip, "paper_orchestra_br.zip", "application/zip")
with tabs[1]:
    st.subheader("Busca independente no Crossref")
    query = st.text_input("Termos de busca (públicos)")
    if st.button("Pesquisar literatura") and query.strip():
        try:
            response = requests.get("https://api.crossref.org/works", params={"query.bibliographic": query, "rows": 15}, timeout=25)
            response.raise_for_status()
            rows = []
            for item in response.json()["message"]["items"]:
                rows.append({"Título": (item.get("title") or [""])[0], "DOI": item.get("DOI", ""), "Periódico": (item.get("container-title") or [""])[0]})
            st.dataframe(rows, use_container_width=True)
            st.caption("Metadados do Crossref; a relevância e o texto integral devem ser avaliados pelo pesquisador.")
        except (requests.RequestException, ValueError, KeyError):
            st.error("Falha na consulta ao Crossref.")
with tabs[2]:
    st.subheader("Verificação de registros DOI")
    doi_text = st.text_area("Um DOI por linha (até 20)")
    if st.button("Verificar DOI"):
        from urllib.parse import quote
        results = []
        for raw_doi in doi_text.splitlines()[:20]:
            doi = re.sub(r"^https?://(?:dx\.)?doi\.org/|^doi:\s*", "", raw_doi.strip(), flags=re.I)
            if not doi:
                continue
            if not re.fullmatch(r"10\.\d{4,9}/\S+", doi):
                results.append({"DOI": doi, "Status": "Formato inválido"})
                continue
            try:
                response = requests.get("https://api.crossref.org/works/" + quote(doi, safe=""), timeout=12)
                if response.status_code == 404:
                    results.append({"DOI": doi, "Status": "Não localizado no Crossref"})
                else:
                    response.raise_for_status()
                    item = response.json()["message"]
                    results.append({"DOI": doi, "Status": "Registro localizado", "Título": (item.get("title") or [""])[0]})
            except (requests.RequestException, ValueError, KeyError):
                results.append({"DOI": doi, "Status": "Consulta inconclusiva"})
        st.dataframe(results, use_container_width=True)
        st.caption("Existência de DOI não comprova que a fonte sustenta a afirmação. Outras agências podem registrar DOIs.")
with tabs[3]:
    st.markdown("""
### Fluxo de trabalho
1. Registre hipótese, método, resultados e limitações reais.
2. Busque literatura e confira a pertinência dos artigos.
3. Gere o manuscrito com o motor original.
4. Audite referências e compare resultados com os dados de origem.
5. Ajuste o formato às exigências do periódico e declare o uso de IA quando aplicável.

**Limites:** a preferência de idioma é enviada como instrução, não garantida. Os templates disponíveis são os do projeto original; ABNT/UFC e DOCX ainda não foram implementados. A busca Crossref é independente da revisão automatizada. O modo de geração de código para gráficos foi desativado nesta interface por segurança. Execute o motor em ambiente isolado, com permissões mínimas. A autenticação compartilhada e as quotas em memória são controles básicos de protótipo; não equivalem a isolamento multiusuário nem a limite financeiro de API.
""")
