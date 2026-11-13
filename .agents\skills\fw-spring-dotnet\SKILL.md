---
name: fw-spring-dotnet
description: Spring Boot + ASP.NET Core bypass surface — actuator exposure, SpEL/OGNL injection, mass-binding, JWT authority confusion, Kestrel/IIS request-smuggling edges, view-state/deserialization paths. Use on actuator/ paths, .NET __RequestVerificationToken / .AspNetCore cookies, Whitelabel error pages, Spring trace dumps.
sources: spring_security_docs, microsoft_learn, hackerone_public, ghostcat_viewstate_research
report_count: 10
---

## Spring Boot

- **Actuator:** `/actuator/env/heapdump/mappings/sessions` — env (keys!), heap (sessions/tokens), mappings (hidden routes). `env` POST-to-write on old builds = RCE adj.
- **SpEL:** user input in `@Value`/search-sort expressions: `#{7*7}` / `${7*7}` → 49 = eval. Sort/filter params first.
- **Mass binding:** extra JSON props bind to domain object (`admin=true`) where DTO absent.
- **JWT:** `authorities` claim trusted verbatim — forge role claim with found/weak key; `none` where parser allows.

## ASP.NET Core

- **Model binding:** same mass-assignment via extra form/JSON fields; `[FromQuery]` unexpected bind sources.
- **ViewState (Framework):** leaked `machineKey` → signed payload forge (see re/fw notes); Core antiforgery token reuse across endpoints.
- **Kestrel/IIS:** header-case + `Transfer-Encoding` smuggle edges at the IIS↔Kestrel handoff — desync probe via timing differential.
- **Static-file middleware before auth:** `/wwwroot`-adjacent + backup paths (`.bak`, `~`) served unauthenticated.

## Shared

- Error pages (Whitelabel / DeveloperException) leak queries + bindings → exact injection syntax.
- Health/info endpoints enumerate versions → N-day mapping.

## Evidence

SOLID = gated-data/effect via bypassed control + fresh-session replay; eval = `49` (or calc output) in response; actuator = redacted-structure proof (key names, never values).
