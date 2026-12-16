FROM python:3.12-slim

# FFmpeg faz a montagem do vídeo; a fonte DejaVu é usada nas legendas e miniaturas
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

# O Hugging Face Spaces exige um usuário sem privilégios de root (uid 1000)
RUN useradd -m -u 1000 user
WORKDIR /home/user/app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user . .

ENV DARK_STUDIO_HOME=/home/user/data PORT=7860
RUN mkdir -p /home/user/data && chown user /home/user/data

USER user
EXPOSE 7860
CMD ["sh", "-c", "uvicorn server:app --host 0.0.0.0 --port ${PORT}"]
