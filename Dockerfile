# Imagem do backend do GG Tracker.
#
#   docker build -t gg-tracker .
#   docker run --rm -p 5050:5050 gg-tracker

FROM python:3.12-slim

WORKDIR /app

# As dependências são instaladas antes de copiar o código: assim o Docker
# reaproveita esta etapa enquanto o requirements.txt não mudar.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY gg_tracker/ gg_tracker/
COPY tests/ tests/
COPY demonstracao.py .

# Dentro do contêiner o servidor precisa escutar em todas as interfaces.
ENV GG_HOST=0.0.0.0 \
    GG_PORTA=5050 \
    PYTHONUNBUFFERED=1

EXPOSE 5050

CMD ["python", "-m", "gg_tracker"]
