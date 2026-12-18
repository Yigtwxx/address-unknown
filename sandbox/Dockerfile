# Workload image for the OpenShell sandbox. The agent runs its commands here.
# Build it with the container engine the local gateway uses:
#   docker build -t address-unknown-sandbox:0.1 sandbox
FROM python:3.13.18-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# OpenShell needs a non-root user and a writable workspace.
RUN groupadd -g 1000 sandbox \
    && useradd -m -u 1000 -g sandbox sandbox \
    && install -d -o sandbox -g sandbox /sandbox

USER sandbox
WORKDIR /sandbox
# OpenShell replaces the command with its supervisor.
CMD ["sleep", "infinity"]
