# Privacy in DocCheck

The desktop program needs no account, activation, subscription or server connection. It has no analytics client, crash uploader or automatic update request.

**Stored locally.** The project database includes contact fields you supply, absolute paths, names, requirements, preferences, fingerprints, dates, decisions and activity history. Extracted document bodies are processed in memory. They are not stored as a searchable text index. Windows portable mode stores project data beside the executable. Protect this folder when moving the program. [Data model](docs/database.md)

**Outside the database.** Source files remain where you put them. Folder sorting writes copies only after confirmation. Exports, copies, demo files, clipboard contents, mail drafts and backups can contain sensitive information. The database is unencrypted. A password is optional for backups. A restore first saves the previous database as an unencrypted local safety copy.

**Network boundaries.** Local scans and reports work offline. A network folder uses the operating system's file services and credentials. Choose trusted locations. Opening a mail client hands over the destination and draft. The client may sync drafts. Copying uses the system clipboard, which may sync if enabled. The application never sends a message by itself. The optional assistant requires a separate trusted local Ollama installation, a configured model and an explicit confirmation for each excerpt. See [local processing](docs/extras.md).

**Control.** Disable scheduled checks in Settings. Disconnect sources and rescan to remove their results. Archiving a company keeps its record. For complete removal, close the app and remove the data folder shown in Settings, your backups, exported files and any copies you made. Uninstalling the application is designed to preserve projects. Never include private records in a public issue.
