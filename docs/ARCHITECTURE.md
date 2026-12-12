# Package boundaries

| Package | Responsibility | Allowed internal dependencies |
|---|---|---|
| `app` | Construct adapters and inject them into services | All packages for wiring |
| `presentation` | Validate requests and format responses | Public BL services and shared |
| `bl` | Apply business rules | DAL interfaces, shared and other BL packages through their service modules |
| `dal` | Implement storage and external access | DAL interfaces and shared |
| `shared` | Provide common types, configuration and utilities | Shared only |

## How the checks work

Layer order blocks upward imports. A separate rule forbids a direct jump from
presentation to DAL while permitting a service to call a storage interface.
The ports rule keeps concrete adapters out of business logic and interface
definitions. The protected rule treats each immediate child of `bl` as a package
with a public `service.py`. The composition root can import internal classes for wiring.

Static checks cover Python imports. Reviewers still check that wiring contains
no business rules and that adapters satisfy the semantics of their interfaces.

## Planned call paths

- A tree request enters the HTTP router. The router calls the assembly service,
  which asks an injected verdict store for the authorised run's data. The
  composition root selects the implementation.
- A research agent submits a verdict to the research service in process.
  The service calls verification through its public service module, then
  saves the accepted evidence through an injected store.
