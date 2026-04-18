PORTNAME=    seerr
DISTVERSION= 3.2.0
CATEGORIES=  www

MAINTAINER=	patrick@crandol.com
COMMENT=	Open-source media request and discovery manager for Jellyfin, Plex, and Emby
WWW=		https://docs.seerr.dev/

LICENSE=	MIT

BUILD_DEPENDS=	${LOCALBASE}/bin/node:www/node22
RUN_DEPENDS=	${LOCALBASE}/bin/node:www/node22

USES=		python:build

PNPM_VERSION=	10.24.0
PREFETCH_FILE=	${PORTNAME}-${DISTVERSION}-node22-amd64-modules.tar.gz

MASTER_SITES=	https://github.com/seerr-team/seerr/archive/refs/tags/:source \
		https://github.com/pattems/seerr-freebsd-amd64/releases/download/v${DISTVERSION}/:prefetch \
		https://registry.npmjs.org/pnpm/-/:pnpm

DISTFILES=	v${DISTVERSION}.tar.gz:source \
		${PREFETCH_FILE}:prefetch \
		pnpm-${PNPM_VERSION}.tgz:pnpm

EXTRACT_ONLY=	v${DISTVERSION}.tar.gz

WRKSRC=		${WRKDIR}/seerr-${DISTVERSION}

SUB_FILES=	seerr
SUB_LIST=	LOCALBASE=${LOCALBASE} \
		DATADIR=${DATADIR}

USERS=		seerr
GROUPS=		seerr

USE_RC_SUBR=	seerr

ONLY_FOR_ARCHS=	amd64

.include <bsd.port.pre.mk>

NODE=		${LOCALBASE}/bin/node
PNPM=		${WRKDIR}/pnpm/package/dist/pnpm.cjs
PNPM_CMD=	${NODE} ${PNPM}
PNPM_ENV=	CYPRESS_INSTALL_BINARY=0 \
		HOME=${WRKDIR} \
		npm_config_cache=${WRKDIR}/.npm \
		COREPACK_ENABLE_STRICT=0 \
		PATH=${WRKDIR}/bin:${PATH}

post-extract:
	# Extract pnpm into workdir
	${MKDIR} ${WRKDIR}/pnpm
	${TAR} -xzf ${DISTDIR}/pnpm-${PNPM_VERSION}.tgz -C ${WRKDIR}/pnpm
	# Create a pnpm shim so build scripts can invoke pnpm by name
	${MKDIR} ${WRKDIR}/bin
	${ECHO_CMD} '#!/bin/sh' > ${WRKDIR}/bin/pnpm
	${ECHO_CMD} 'exec ${NODE} ${PNPM} "$$@"' >> ${WRKDIR}/bin/pnpm
	chmod +x ${WRKDIR}/bin/pnpm
	# Extract pre-fetched node_modules into source tree
	${TAR} -xzf ${DISTDIR}/${PREFETCH_FILE} -C ${WRKSRC}

post-patch:
	# Patch package.json: force native deps as non-optional, allow build scripts
	${PYTHON_CMD} ${FILESDIR}/fix-package-json.py ${WRKSRC}/package.json

pre-build:
	# Patch Next.js SWC to use WASM fallback (no FreeBSD native binary available)
	${SH} ${FILESDIR}/fix-swc.sh ${WRKSRC}

do-build:
	cd ${WRKSRC} && \
		${SETENV} ${PNPM_ENV} NODE_ENV=production \
		${PNPM_CMD} build
	# Fix broken SQLite migrations (fresh install bug, upstream issue)
	${PYTHON_CMD} ${FILESDIR}/fix-migrations.py ${WRKSRC}/dist/migration/sqlite/
	# Rebuild native addons against system libraries
	cd ${WRKSRC} && \
		${SETENV} ${PNPM_ENV} \
		${PNPM_CMD} rebuild bcrypt better-sqlite3 sharp sqlite3
	# Prune dev dependencies before staging
	cd ${WRKSRC} && \
		${SETENV} ${PNPM_ENV} \
		${PNPM_CMD} prune --prod || true

do-install:
	${MKDIR} ${STAGEDIR}${DATADIR}
	${MKDIR} ${STAGEDIR}${DATADIR}/config
	(cd ${WRKSRC} && ${COPYTREE_SHARE} dist ${STAGEDIR}${DATADIR})
	(cd ${WRKSRC} && ${COPYTREE_SHARE} node_modules ${STAGEDIR}${DATADIR})
	${INSTALL_DATA} ${WRKSRC}/package.json ${STAGEDIR}${DATADIR}

# To regenerate the node_modules prefetch tarball after a version update:
#   make prefetch
# Requires network access. The resulting tarball must be uploaded to
# the distfiles hosting location and distinfo updated with make makesum.
PREFETCH_TIMESTAMP=	61171200

${DISTDIR}/${PREFETCH_FILE}:
	${MKDIR} ${WRKDIR}/pnpm
	${TAR} -xzf ${DISTDIR}/pnpm-${PNPM_VERSION}.tgz -C ${WRKDIR}/pnpm
	${MKDIR} ${WRKDIR}/bin
	${ECHO_CMD} '#!/bin/sh' > ${WRKDIR}/bin/pnpm
	${ECHO_CMD} 'exec ${NODE} ${PNPM} "$$@"' >> ${WRKDIR}/bin/pnpm
	chmod +x ${WRKDIR}/bin/pnpm
	${TAR} -xzf ${DISTDIR}/v${DISTVERSION}.tar.gz -C ${WRKDIR}
	${PYTHON_CMD} ${FILESDIR}/fix-package-json.py ${WRKSRC}/package.json
	cd ${WRKSRC} && \
		${SETENV} ${PNPM_ENV} \
		${PNPM_CMD} add bcrypt better-sqlite3 sharp sqlite3
	cd ${WRKSRC} && \
		${SETENV} ${PNPM_ENV} \
		${PNPM_CMD} install --frozen-lockfile
	find ${WRKSRC}/node_modules -name "*.node" -delete
	find ${WRKSRC}/node_modules -type d -exec chmod 755 {} \;
	cd ${WRKSRC} && \
		mtree -cbnSp node_modules | mtree -C | sed \
		-e 's:time=[0-9.]*:time=${PREFETCH_TIMESTAMP}.000000000:' \
		-e 's:\([gu]id\)=[0-9]*:\1=0:g' \
		-e 's:flags=.*:flags=none:' \
		-e 's:^\.:./node_modules:' > ${WRKDIR}/node-modules.mtree
	tar -cz --options 'gzip:!timestamp' \
		-f ${DISTDIR}/${PREFETCH_FILE} \
		@${WRKDIR}/node-modules.mtree
	${RM} -rf ${WRKDIR}

prefetch: ${DISTDIR}/${PREFETCH_FILE}

.include <bsd.port.post.mk>