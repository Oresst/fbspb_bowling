// Run the MinIO client in the shell-free initialization container.
package main

import (
	"log"
	"os"
	"os/exec"
)

func run(args ...string) {
	cmd := exec.Command("/mc", args...)
	cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
	if err := cmd.Run(); err != nil {
		log.Fatal(err)
	}
}

func main() {
	const user = "fbspb-django"
	const policy = "fbspb-media-access"
	secret := os.Getenv("MINIO_APP_PASSWORD")
	if secret == "" {
		log.Fatal("MINIO_APP_PASSWORD is required")
	}
	run("mb", "--ignore-existing", "storage/fbspb-media")
	run("anonymous", "set-json", "/public-read.json", "storage/fbspb-media")
	run("admin", "policy", "create", "storage", policy, "/policy.json")
	run("admin", "user", "add", "storage", user, secret)
	run("admin", "policy", "attach", "storage", policy, "--user", user)
}
