FROM python:3.11-slim-bookworm
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PAPERBR_HOSTED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
    texlive-latex-base texlive-latex-extra texlive-fonts-recommended \
    texlive-science texlive-bibtex-extra latexmk libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home --uid 10001 research && chown -R research:research /app
USER research
CMD ["sh", "-c", "exec streamlit run br/app.py --server.address 0.0.0.0 --server.port ${PORT:-8501} --server.headless true --server.maxUploadSize 20"]
