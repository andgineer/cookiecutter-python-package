FROM andgineer/lean-python

# Local-specific script to set up corporate proxy etc
ARG SSL_CERT_FILE
ENV SSL_CERT_FILE=$SSL_CERT_FILE
ENV REQUESTS_CA_BUNDLE=$SSL_CERT_FILE
#ENV AWS_CA_BUNDLE=$SSL_CERT_FILE
#ENV NODE_EXTRA_CA_CERTS=$SSL_CERT_FILE
#ENV CURL_CA_BUNDLE=$SSL_CERT_FILE
COPY .setup-scripts* /.setup-scripts
RUN /.setup-scripts/debian.sh || true

{% if cookiecutter.dependencies == "uv" or cookiecutter.anaconda %}
COPY pyproject.toml uv.lock /build/
RUN uv export --project /build --frozen --no-dev --no-emit-project -o /tmp/requirements.txt \
    && uv pip install -r /tmp/requirements.txt
{% else %}
COPY requirements.txt /build/
RUN uv pip install -r /build/requirements.txt
{% endif %}
COPY pyproject.toml README.md LICENSE /build/
COPY src/ /build/src/
# The build context has no usable Git data, so the version comes from the caller.
ARG VERSION=0.0.0
RUN SETUPTOOLS_SCM_PRETEND_VERSION=$VERSION uv pip install --no-deps /build

ENTRYPOINT ["{{ cookiecutter.package_name }}"]
