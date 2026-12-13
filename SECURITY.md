# Operator safety

Use this as a private administrative console. Prefer a local installation. For hosted use restrict who can reach the console, use HTTPS and a unique operator password. Everyone with the operator password can retrieve stored deployments. There is no separate per-user access control or built-in MFA.

The Hub receives SSH secrets in memory. Confirm both host fingerprints independently before authorizing a deployment. Encrypted job records and the key that opens them live in the same data directory. Protect the entire directory and its backups. Do not collect request bodies in proxy logs.

Keep client files, subscription links, QR codes and access exports out of Git and support tickets. Revoke exposed access at its source. Rotating profile IDs does not revoke a subscription URL.

Use the hash-locked production requirements. Review updates and run the offline tests before deploying. Tests use fixtures and do not certify external binaries, target machines, network policies or live client behavior. For reports, use private vulnerability reporting if enabled or contact the maintainer privately. Never post credentials or live access links.
