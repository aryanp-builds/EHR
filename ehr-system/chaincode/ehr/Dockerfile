# Chaincode-as-a-Service image for the EHR chaincode.
#
# The static binary `ehrcc` is built on the host (CGO_ENABLED=0, -mod=vendor) by
# scripts/finish_fabric.sh before `docker build`, so this image needs no base
# image download and no in-container compilation — it just ships the binary.
# The peer dials CHAINCODE_SERVER_ADDRESS (TLS disabled), set at `docker run`.
ARG CC_SERVER_PORT=9999
FROM scratch
COPY ehrcc /ehrcc
ENTRYPOINT ["/ehrcc"]
