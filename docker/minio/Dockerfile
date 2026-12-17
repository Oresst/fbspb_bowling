FROM golang:1.25 AS builder
ENV CGO_ENABLED=0 GOBIN=/out
RUN go install github.com/minio/minio@v0.0.0-20260212201848-7aac2a2c5b7c
RUN go install github.com/minio/mc@v0.0.0-20251106162529-77f82e18b540

COPY init.go /src/init.go
RUN go build -o /out/init-storage /src/init.go

FROM scratch
COPY policy.json public-read.json /
ENV HOME=/root TMPDIR=/tmp
COPY --from=builder /tmp/ /tmp/
COPY --from=builder /out/ /
ENTRYPOINT ["/minio"]
