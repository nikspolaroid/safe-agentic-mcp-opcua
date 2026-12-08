FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY policies ./policies
RUN pip install --no-cache-dir .
EXPOSE 4840
CMD ["cell-sim", "--endpoint", "opc.tcp://0.0.0.0:4840/safe-cell/"]
