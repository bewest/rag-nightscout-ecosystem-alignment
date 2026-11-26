ARG APP_IMAGE
FROM ${APP_IMAGE}
USER root
WORKDIR /opt/fixture
COPY tools/mt-bench/kubernetes/bulk-fixture/package*.json ./
RUN apk add --no-cache --virtual .fixture-build npm \
 && apk add --no-cache python3 \
 && npm ci --ignore-scripts --no-audit --no-fund \
 && apk del .fixture-build
COPY tools/mt-bench/m7-joined/edge_base.py tools/mt-bench/m7-joined/populated_history.py tools/mt-bench/m7-joined/looping_history*.py ./
COPY tools/mt-bench/kubernetes/bulk-fixture/generate.py tools/mt-bench/kubernetes/bulk-fixture/load.cjs tools/mt-bench/kubernetes/bulk-fixture/devicestatus.cjs ./
ENV PYTHONDONTWRITEBYTECODE=1
USER node
ENTRYPOINT ["node", "/opt/fixture/load.cjs"]
