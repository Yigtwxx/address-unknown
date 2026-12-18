# Image for the Address Unknown middleware. Build with scripts/build_guard.sh,
# which generates the gRPC stubs and the hashed requirements first.
#
# Why a container: on WSL 2 the gRPC server's dual-stack socket is relayed to
# Windows as [::1] only, so sandbox supervisors in Docker Desktop cannot reach
# it through host.docker.internal. A published container port is reachable
# from both the gateway in WSL (127.0.0.1) and the supervisors.
FROM python:3.13.18-slim AS builder
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY build/guard-requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt

FROM python:3.13.18-slim
RUN useradd --create-home --uid 10001 guard
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY src/address_unknown /app/address_unknown
USER guard
EXPOSE 50061
ENTRYPOINT ["python", "-m", "address_unknown.middleware", "--listen", "0.0.0.0:50061"]
