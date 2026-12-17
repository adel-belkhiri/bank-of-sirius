.PHONY: docker-base-images
docker-base-images: $(foreach dir,$(BASE_IMAGES),docker-image-build/$(dir)) ## Build base images inherited by other images

.PHONY: docker-java-images
docker-java-images: $(addprefix docker-image-build/src/,$(JAVA_DOCKER_PROJECTS)) ## Build Java container images

$(addprefix docker-image-build/src/,$(JAVA_DOCKER_PROJECTS)): docker-image-build/base-images/java java-instrument-sdk

.PHONY: java-instrument-sdk
java-instrument-sdk: java-build
	$Q bash build/bin/instrument-java-sdk.sh $(JAVA_DOCKER_PROJECTS)

.PHONY: docker-python-images
docker-python-images: docker-image-build/base-images/python $(foreach project,$(PYTHON_PROJECTS),docker-image-build/src/$(project)) ## Build Python container images

.PHONY: docker-python-sdk
docker-python-sdk: docker-image-build/base-images/python
	$Q $(DOCKER_BUILD) -f base-images/python/Dockerfile.sdk -t bos-python-sdk base-images/python

docker-image-build/src/contacts docker-image-build/src/frontend docker-image-build/src/userservice: docker-image-build/src/python-common docker-python-sdk

.PHONY: docker-python-dev-images
docker-python-dev-images: docker-image-build/base-images/python docker-image-build/base-images/python-dev

.PHONY: docker-db-images
docker-db-images: $(foreach project,$(DB_PROJECTS),docker-image-build/src/$(project)) ## Build database container images

.PHONY: docker-nginx-images
docker-nginx-images: docker-image-build/src/nginx ## Build NGINX with the patched OpenTelemetry C++ SDK

docker-image-build/src/nginx: docker-image-build/base-images/java

.PHONY: docker-all-images
docker-all-images: docker-db-images docker-java-images docker-python-images docker-nginx-images ## Build all container images

COMPOSE_PYTHON_PROJECTS := $(filter-out python-common loadgenerator,$(PYTHON_PROJECTS))
ensure-compose-images = $(DOCKER) image inspect $(addprefix $(IMAGE_NAME_PREFIX),$(1)) >/dev/null 2>&1 || $(MAKE) $(2)

.PHONY: docker-instrumented-images
docker-instrumented-images: docker-java-images docker-nginx-images $(foreach project,$(COMPOSE_PYTHON_PROJECTS),docker-image-build/src/$(project)) ## Rebuild images with instrumented OpenTelemetry libraries

.PHONY: compose-up
compose-up: ## Build missing local service images and start the development stack
	$Q set -e
	$(DOCKER) compose config -q
	$(DOCKER) info >/dev/null
	if [[ ! -e jwt_keys/jwtRS256.key && ! -e jwt_keys/jwtRS256.key.pub ]]; then
		(cd jwt_keys && sh -e generate_dev_secret.sh)
	elif [[ ! -s jwt_keys/jwtRS256.key || ! -s jwt_keys/jwtRS256.key.pub ]]; then
		echo "Incomplete JWT key pair in jwt_keys. Restore the missing key before starting." >&2
		exit 1
	fi
	$(call ensure-compose-images,$(DB_PROJECTS),docker-db-images)
	$(call ensure-compose-images,$(JAVA_DOCKER_PROJECTS),docker-java-images)
	$(call ensure-compose-images,$(COMPOSE_PYTHON_PROJECTS),PYTHON_PROJECTS='python-common $(COMPOSE_PYTHON_PROJECTS)' docker-python-images)
	$(call ensure-compose-images,nginx,docker-nginx-images)
	$(DOCKER) compose up -d

.PHONY: docker-image-build/%
.ONESHELL:
docker-image-build/%: ; $(info $(M) building container image for $(notdir $@)) $Q
	BASENAME="$(notdir $@)"
	SHORTNAME="$(IMAGE_NAME_PREFIX)$${BASENAME}"
	DIR="$(CURDIR)$(subst docker-image-build,,$@)"
	cd "$${DIR}"
	$(DOCKER_BUILD) --tag "$${SHORTNAME}" --tag "$(IMAGE_PREFIX)/$${SHORTNAME}:latest" --tag "$(IMAGE_PREFIX)/$${SHORTNAME}:v$(VERSION)" .
