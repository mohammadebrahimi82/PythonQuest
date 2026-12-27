FROM python:3.12-slim AS compiler
WORKDIR /build
COPY sandbox/ ./sandbox/
RUN pip install --no-cache-dir -r sandbox/requirements.txt && python sandbox/build.py /python.wasm

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=compiler /python.wasm /opt/quest/python.wasm
ENV QUEST_WASM=/opt/quest/python.wasm
CMD ["python", "start.py"]
