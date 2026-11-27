# Fixture-files tool image: the selected application image plus the offline builder and the restore.
# A fixture image adds one built directory at /fixture (Dockerfile.fixture).
ARG APP_IMAGE
FROM ${APP_IMAGE}
USER root
WORKDIR /opt/fixture
COPY tools/mt-bench/kubernetes/fixture-files/package*.json ./
RUN apk add --no-cache --virtual .fixture-build npm \
 && apk add --no-cache python3 zstd postgresql16-client \
 && npm ci --ignore-scripts --no-audit --no-fund \
 && apk del .fixture-build
COPY tools/mt-bench/m7-joined/edge_base.py tools/mt-bench/m7-joined/populated_history.py tools/mt-bench/m7-joined/looping_history*.py ./
COPY tools/mt-bench/kubernetes/fixture-files/*.cjs tools/mt-bench/kubernetes/fixture-files/generate.py ./
ENV PYTHONDONTWRITEBYTECODE=1
USER node
ENTRYPOINT ["node", "/opt/fixture/restore.cjs"]
