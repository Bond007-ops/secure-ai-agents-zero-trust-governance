# Copyright 2026 Google LLC
# Modified for non-root execution and managed gateway trust.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

FROM python:3.13-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install only the public CA certificates from the verified gateway.
COPY gateway-trust/ /usr/local/share/ca-certificates/agent-gateway/
RUN test -s /usr/local/share/ca-certificates/agent-gateway/gateway-0.crt && update-ca-certificates
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
ENV REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
ENV GRPC_DEFAULT_SSL_ROOTS_FILE_PATH=/etc/ssl/certs/ca-certificates.crt

RUN adduser --disabled-password --gecos "" myuser && \
    chown -R myuser:myuser /app

COPY --chown=myuser:myuser . .

USER myuser

ENV PATH="/home/myuser/.local/bin:$PATH"
ENV PYTHONPATH="/app:/app/app"

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port $PORT"]
