# Security and data handling

This is a local research/portfolio application, not a hardened multi-user service.

The app stores uploaded PDFs and indexes under `data/` and extracted OCR text under `cache/ocr/`. These paths are excluded from Git, but they remain on disk until removed. Stop the app before cleaning retained document data.

The default Streamlit endpoint binds to loopback. Do not expose it directly to the public internet. A hosted deployment needs authentication, authorization, HTTPS, upload/resource limits, and a document-retention policy.

## Reporting a vulnerability

If private vulnerability reporting is enabled on the repository, use GitHub's **Report a vulnerability** option. Otherwise, open an issue asking for a private reporting channel without including sensitive details. Never place credentials, uploaded policy contents, or student information in a public issue.

No paid API key is needed for the default local configuration. Keep any future credentials in environment variables or an ignored local configuration file.
