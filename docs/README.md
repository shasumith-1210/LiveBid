# LiveBid Documentation

This directory contains the implementation-oriented project documentation. The source code, migrations, Compose configuration, and CI workflow are authoritative when a document and implementation disagree; please update the relevant document when behavior changes.

| Document | Contents |
|---|---|
| [Architecture](ARCHITECTURE.md) | Components, request paths, bid transaction, scheduler, deployment diagram |
| [API design](API_DESIGN.md) | Implemented REST routes and Socket.IO event inventory |
| [Business rules](BUSINESS_RULES.md) | Roles, auction lifecycle, bid validation, anti-sniping, deletion |
| [ER diagram](ER_DIAGRAM.md) | Current SQLAlchemy model relationships |
| [Authentication](AUTHENTICATION.md) | Registration, verification, JWT access, refresh cookie, CSRF and password reset |
| [Deployment](DEPLOYMENT.md) | Docker Compose, environment, AWS host operations and security |
| [Development](DEVELOPMENT.md) | Local workflow, migrations, branch and review practices |
| [Testing](TESTING.md) | Backend tests, frontend build, CI workflow |
| [Troubleshooting](TROUBLESHOOTING.md) | Common development and deployment issues |
| [SRS](SRS.md) | Product scope and requirements |

## Diagram compatibility

GitHub renders Mermaid in supported Markdown views, including fenced `mermaid` blocks in repository Markdown files. Diagrams in this documentation therefore remain editable text. For systems that do not render Mermaid, use GitHub's rendered page or export the diagram to SVG/PNG using a Mermaid-compatible renderer. Do not replace source diagrams with screenshots unless a static asset is specifically required.
