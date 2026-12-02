# Implementation decisions

## Framework-specific decisions

- Use Clerk's prebuilt sign-in UI in the React client. Configure the browser with the publishable key and obtain the active session token from Clerk for API calls. [Clerk React quickstart](https://clerk.com/docs/react/getting-started/quickstart)

- Require Clerk bearer session tokens through a FastAPI security dependency on user-owned routes. Verify the signature and authorized origin with Clerk's Python SDK, then validate the issuer and session claims before resolving a user. [Clerk Python guide](https://clerk.com/articles/how-to-add-authentication-to-a-python-backend)

- Consult the official FastAPI documentation when implementing dependency injection, HTTP error handling, or database integration. Resolve user identity with `Depends`, use a yield dependency to close request-scoped database connections, and return expected HTTP failures with `HTTPException`. [Dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/) · [Dependencies with yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/) · [Handling errors](https://fastapi.tiangolo.com/tutorial/handling-errors/) · [SQL databases](https://fastapi.tiangolo.com/tutorial/sql-databases/)

- Group related FastAPI endpoints in resource-specific `APIRouter` modules. Use relative imports within the application, keep shared dependencies in a dedicated module, and register each router with `app.include_router()` at the application entry point. [Bigger Applications](https://fastapi.tiangolo.com/tutorial/bigger-applications/#how-relative-imports-work)
- Name router modules after their resource, such as `routers/sessions.py`, and export their `APIRouter` as `router`.
- Configure model providers through a FastAPI dependency when an endpoint needs generation. Session endpoints depend only on the session repository and user identity.

## Generic decisions

- Document local configuration in the root `.env.example` with blank credential values. Group settings by the entry point or check that uses them.

- Use `user` for ownership in code, filenames, and the schema. Map authenticated identities to stable internal user UUIDs through a unique `provider_user_id` column. Keep provider-specific verification at the authentication boundary and use provider-neutral identifiers in routes, services, repositories, and persistence. Preserve existing ownership records when migrating the schema.

- Keep routes, services, and concrete repository implementations in the `src.core` Python package. Routes handle HTTP input, output, and error mapping. For operations that only read or write data, routes can call repositories directly. When an operation has business logic, its route calls a service that owns that logic and calls the repository. Keep SQL and persistence mapping in the repository.
- Put provider and generation machinery in `core/generation`, business services in `core/services`, and repository interfaces and implementations in `core/repositories`. Use snake_case module names and PascalCase class names, with `Service` or `Repository` suffixes. Each repository implementation implements the corresponding `Protocol` and uses a storage-specific prefix in its name.

- Keep domain models and generation metadata under `core/models`. Use `TutorService.from_provider()` for standard model and kernel construction, and accept prebuilt kernels in the constructor for tests and evaluations. Treat the API as the primary entry point and keep the console as a thin caller while it remains available.

- For each user instruction that changes the work, record its reusable decision here. Use the framework-specific section when the decision depends on framework behavior. Use this section when it applies across frameworks.
- Use an isolated PostgreSQL database for PostgreSQL integration tests. Use an installed local PostgreSQL instance when available and give each test its own schema.
- Store corrections in a dedicated relational table with columns for the original quote, replacement, explanation, and category. Use resource names for review tables.
- Keep the Python application, migrations, and tests under `server/` and the Vite React client under `client/`. Use React Router for navigation, TanStack Query for API requests, and Tailwind CSS for styling.
