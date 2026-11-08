FROM nginxinc/nginx-unprivileged:stable-alpine@sha256:f5116ed4606f3eb015dd4a8e28cb9b351476dc0ad4bc6e9f93b19cec130cdf03
# Runtime keys are generated per task by keygen; these build certificates are never copied.
COPY infra/docker/tls.conf.template /etc/nginx/templates/default.conf.template
ENV NGINX_ENVSUBST_OUTPUT_DIR=/tmp UPSTREAM_PORT=8000
COPY infra/docker/nginx.conf /etc/nginx/nginx.conf
USER 10001:10001
EXPOSE 8443
ENTRYPOINT ["/bin/sh", "-ec"]
CMD ["envsubst '${UPSTREAM_PORT}' < /etc/nginx/templates/default.conf.template > /tmp/shrike.conf; exec nginx -g 'daemon off;'"]
