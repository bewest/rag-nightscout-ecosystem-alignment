# PG-SCALE replay tools: the app image (node-postgres from the core's lockfile) plus the replay driver, the sampler, the
# replay templates and the target fixture's manifest. Built once per templates/fixture pair; pushed by digest.
#   docker build --build-arg APP_IMAGE=<app image by digest> -f tools/mt-bench/pg-replay/Dockerfile -t <tag> <context dir>
# The context dir holds driver.cjs, resolve.cjs, sampler.cjs, converge-db.cjs, templates.json and MANIFEST.json (runbook step "tools image").
ARG APP_IMAGE
FROM ${APP_IMAGE}
WORKDIR /opt/app
COPY driver.cjs resolve.cjs sampler.cjs converge-db.cjs templates.json MANIFEST.json /opt/pgscale/
ENV PGREPLAY_APP=/opt/app
ENTRYPOINT []
