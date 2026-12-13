FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1

COPY requirements-onnx.txt .
RUN pip install --no-cache-dir -r requirements-onnx.txt

# Install basic-pitch without TensorFlow. With ONNX Runtime present and
# TensorFlow absent, basic-pitch selects its bundled nmp.onnx model.
RUN pip install --no-cache-dir basic-pitch==0.4.0 --no-deps

# Bake librosa/numba's JIT cache into the image so the first real transcription
# does not spend ~30s compiling on a cold instance.
ENV NUMBA_CACHE_DIR=/app/.numba_cache
COPY warmup_numba.py .
RUN python warmup_numba.py

COPY . .

RUN mkdir -p temp

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
