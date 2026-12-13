# Operator safety

Use this as a private administrative console. Prefer a local installation. For hosted use restrict who can reach the console, use HTTPS and a unique operator password. Each user sees their own deployments. Pre-upgrade jobs belong to operator. Registration is open. Restrict access at the reverse proxy for a private installation. Rate-limit signup and preflight requests, and restrict outbound connections to authorized servers where possible. Members can initiate SSH connections from this service and share one installation worker. There is no built-in MFA or email password reset.

The SQLite database stores usernames and salted scrypt verifiers. The initial local operator password file is sensitive. After the database exists, changing the bootstrap password file or environment variable does not reset the password. Back up the database, deployment files and key securely. Never remove the account database to reset a single login.

The Hub receives SSH secrets in memory. Confirm both host fingerprints independently before authorizing a deployment. Local defaults keep the encryption key beside job files. For hosting, mount a separate read-only Fernet key at RELAYDESK_KEY_FILE. The running service and host administrators can still access decrypted data. Protect the entire directory and its backups. Do not collect request bodies in proxy logs.

Keep client files, subscription links, QR codes and access exports out of Git and support tickets. Revoke exposed access at its source. Rotating profile IDs does not revoke a subscription URL.

Use the hash-locked production requirements. Review updates and run the offline tests before deploying. Tests use fixtures and do not certify external binaries, target machines, network policies or live client behavior. For reports, use private vulnerability reporting if enabled or contact the maintainer privately. Never post credentials or live access links.
