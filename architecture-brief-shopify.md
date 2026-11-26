# Architecture Brief: Shopify (storefront and checkout)

Deliverable 1 of the [session handout](06-session-handout.md), using
[templates/architecture-brief.md](templates/architecture-brief.md). It also
holds handout Parts 1 to 4 (company choice, first snapshot, evidence matrix,
AI challenge) and the three risks from the prototype comparison (Part 8).

> Who did this: Claude Code did a delegated pass on 2026-11-26 (the workshop is a
> group activity; there was no group). Owner review is pending. Every claim below
> points to a public source that was opened and read on 2026-11-26, or is
> labelled as an assumption.

## Part 1: Company and scope

- **Company:** Shopify
- **Core product:** a commerce platform: merchants run online shops (storefront,
  checkout, admin) on Shopify's software.
- **Product scope for this brief:** storefront (the shop pages buyers browse) and
  checkout (paying for an order).
- **Why it is interesting for PMs:** Shopify publicly chose *not* to split its main
  application into microservices and built a "modular monolith" instead, then
  wrote openly about what worked and what did not. That is the same monolith
  versus multi-service question our prototypes test, at a very different scale.

## Sources

All six are Shopify's own engineering blog (primary sources) plus one public code
repository. Dates matter: the newest is from 2024, most are from 2018 to 2020.

| # | Source | What it supports | Confidence |
|---|---|---|---|
| S1 | [Deconstructing the Monolith](https://shopify.engineering/deconstructing-monolith-designing-software-maximizes-developer-productivity), K. Westeinde, 2019-02-21 | Rails monolith, the choice of a modular monolith over microservices and the reasons, componentization by business domain (orders, shipping, inventory, billing) | Known |
| S2 | [Under Deconstruction: The State of Shopify's Monolith](https://shopify.engineering/shopify-monolith), P. Müller, 2020-09-16 | Size (over 2.8 million lines of Ruby, 37 components), Packwerk replaced the earlier tool Wedge, storefront rendering and card vaulting run as separate services | Known |
| S3 | [A Pods Architecture To Allow Shopify To Scale](https://shopify.engineering/a-pods-architecture-to-allow-shopify-to-scale), X. Denis, 2018-03-02 | Shops grouped into isolated "pods" with their own datastores, routing by a load-balancer component ("Sorting Hat"), one pod's failure should not take down the platform | Known |
| S4 | [How Shopify Reduced Storefront Response Times with a Rewrite](https://shopify.engineering/how-shopify-reduced-storefront-response-times-rewrite), M. Vaillancourt, 2020-08-20 | Storefront Renderer as a separate single-purpose application reading from replicas; the monolith still handled checkout, admin and API traffic; a "verifier" compared old and new outputs | Known |
| S5 | [E-Commerce at Scale: Inside Shopify's Tech Stack](https://shopify.engineering/blogs/engineering/e-commerce-at-scale-inside-shopifys-tech-stack), K. Shatrov, 2018-08-08 | Stack in 2018: Rails, MySQL, Redis, Memcached, Kafka (used by some services), Docker, Kubernetes on Google Kubernetes Engine, Nginx + Lua/OpenResty; peak about 80,000 requests per second at that time | Known (for 2018) |
| S6 | [A Packwerk Retrospective](https://shopify.engineering/a-packwerk-retrospective), G. McGibbon and C. Salzberg, 2024-02-07 | Limits of the boundary tool; domain-based components did not match how the code really runs; shift toward packages organised by function | Known |
| S7 | [github.com/Shopify/packwerk](https://github.com/Shopify/packwerk) | The boundary tool is open source (a Ruby gem that checks which package may use which) | Known |

Not used: job posts and conference talks (not checked in this pass), third-party
summaries (secondary; they repeat S1 to S6).

## Part 2: First snapshot (before the sources were checked)

Written first, from general knowledge, with confidence labels. Kept here unchanged
so the change after Parts 3 and 4 is visible.

| Claim | First label |
|---|---|
| Backend is one very large Ruby on Rails monolith | Likely |
| It is split into internal components with enforced boundaries | Likely |
| Storefront pages are rendered by a separate service | Possible |
| MySQL split into shards; shops grouped into isolated pods | Likely |
| Redis and Memcached for caches and queues | Possible |
| Runs on Kubernetes in Google Cloud | Possible |
| Events between systems go through Kafka | Possible |
| Top priority: staying up during flash sales and Black Friday | Likely |
| Checkout is the most critical flow | Assumption |

## Part 3: Evidence matrix

| Claim | Source | Confidence | What would make it stronger? |
|---|---|---|---|
| The main application is a Ruby on Rails monolith | S1, S2, S5 | Known (2019-2020) | A post from 2025 or later confirming it today |
| Shopify chose a modular monolith over microservices, to avoid network latency, many pipelines and data that is not available when needed | S1 | Known | - |
| Boundaries are checked by a tool (Wedge, then Packwerk) in the pull-request workflow | S1, S2, S7 | Known | - |
| The boundary tool has real limits and is "no longer central" | S6 | Known (2024) | - |
| Storefront rendering is a separate service from the monolith | S2, S4 | Known (2020) | Current docs on how themes are rendered |
| Checkout runs inside the main monolith | S4 (2020) | Likely (may have changed) | A newer checkout architecture post |
| Shops live in isolated pods; one pod's failure should not spread | S3 | Known (2018 design) | Incident reports that show it working |
| MySQL, Redis, Memcached, Kubernetes on Google Cloud | S5 | Known for 2018, Likely today | A newer stack post |
| Kafka carries events for some services | S5 ("some services") | Possible as a general event bus | A data-platform post |
| Flash sales and Black Friday are the top reliability priority | S5 (flash sales named), S3 (outage isolation) | Likely | Public Black Friday traffic numbers from Shopify |
| Checkout is the most critical flow for merchants | none | Assumption | Shopify's own statement or merchant research |

**Rejected:** none of the first claims turned out wrong, but two moved: the separate
storefront renderer went from Possible to Known (S2, S4), and the stack went from
Possible to "Known for 2018" (S5). "Checkout is most critical" stays an assumption:
no source says it.

## Part 4: The AI challenge

The Part 4 prompt was sent unchanged to a **local AI model** (`qwen3.5:4b` via
Ollama, on this PC, 37 seconds; no cloud AI was available). Its full, unedited
answer is in [ai-challenge-shopify.md](ai-challenge-shopify.md). What we did with it:

| Its suggestion | Our decision |
|---|---|
| Called Google Cloud, Kubernetes and "checkout is a separate product" **Known** | **Rejected.** It gave no source. GCP and Kubernetes are only Known for 2018 (S5); nothing we read says checkout is a separate product. The challenger overclaimed in exactly the way the lesson warns about. |
| Put the separate storefront renderer under **Possible / Unknown** | **Rejected.** S2 and S4 state it directly. The model did not have the sources. |
| "Monolith fallacy": the real system may be several services, not one monolith | **Accepted in part.** S2 confirms several separate services and apps exist around the monolith. The brief now says "a modular monolith *plus* separate services". |
| Cache and inventory consistency during flash sales is a PM risk (storefront says in stock, checkout says sold out) | **Accepted as an open question.** No source covers it. |
| Our sources are old; ask for newer evidence | **Accepted.** Added as a confidence note on every row. |
| Ask for internal ADRs and load-test reports | **Rejected as not possible:** they are private. Replaced by "look for public incident and Black Friday posts". |

## Inferred Tech Stack

- **Frontend:** storefront pages from merchant themes (written in Shopify's template
  language Liquid), rendered server-side by the Storefront Renderer (S4). Admin was
  moving to React and TypeScript with GraphQL in 2018 (S5).
- **Backend:** Ruby on Rails modular monolith (S1, S2), plus separate services such as
  the Storefront Renderer and card vaulting (S2), plus many smaller Rails apps (S5).
- **Database / storage:** MySQL, sharded and grouped into pods (S3, S5); Redis and
  Memcached (S5).
- **Infrastructure / cloud:** Docker, Kubernetes on Google Kubernetes Engine (S5, 2018);
  Nginx with Lua/OpenResty for routing (S4, S5).
- **Monitoring / analytics:** Unknown from these sources (S5 names no tool).
- **AI or data components:** Kafka as a message log for some services (S5); the data
  platform was not researched in this pass (Unknown).

## Architecture Style

- **Style:** modular monolith at the core, with a few separate services where one
  workload is very different (read-heavy storefront rendering, sensitive card data),
  on top of a cell-like data layer (pods).
- **Confidence:** Known for 2019 to 2020 (S1, S2, S4); Likely today (S6 from 2024 still
  discusses the monolith).
- **Evidence:** S1 explains the choice; S2 gives size and the split-out services; S6
  reviews the boundary tooling.
- **Important unknowns:** how checkout is built today; how far the 2018 stack still
  holds; how teams own components today.

## Data Flow

Hypothesis (Likely): a buyer's request hits the load balancer, which works out the
shop's pod (S3) and routes the request. A storefront page request goes to the
Storefront Renderer, which reads shop data from replicas and caches results (S4).
Adding to cart and checking out go to the Rails monolith (S4, 2020), which writes
orders to the pod's MySQL shard (S3). Background jobs run through Redis queues (S5).
Some services publish events to Kafka (S5). Where analytics data goes is Unknown.

## Non-Functional Priorities

| Concern | Evidence | PM implication |
|---|---|---|
| Reliability | Pods exist so one failure does not become a platform outage (S3) | A launch plan should ask: "what happens to other shops if this feature breaks one pod?" |
| Scalability | Pods added without touching others (S3); about 80,000 requests per second peak in 2018 (S5) | Features that need data from many shops at once cut across pods and are expensive |
| Performance | The storefront was rewritten as its own service for speed, about 4x faster on average (S4) | Storefront latency is a product metric; anything added to a page must earn its milliseconds |
| Privacy / compliance | Card vaulting is a separate service because it handles sensitive data (S2) | Payment data has its own boundary; features touching it move slower on purpose |
| Maintainability | Modular monolith with checked boundaries; the tool has blind spots (S1, S2, S6) | Boundaries are a team agreement, not a free gift from a tool |

## Product Trade-Offs

- **What this architecture enables:** one codebase and one deploy for most features
  (fast for teams), with separate services only where the need was measured.
- **What it makes harder:** keeping hundreds of developers from tangling the code;
  cross-pod features (anything needing all shops' data).
- **Where technical debt might appear:** boundary violations that tools miss (S6);
  two storefront implementations living side by side during a migration (S4).
- **How this affects analytics or AI readiness:** per-pod data is good for isolation but
  means platform-wide analytics need a separate pipeline (Kafka for some services, S5).
  How Shopify does this today was not researched (Unknown).

## PM Questions for Engineering

1. Is checkout still part of the monolith, and what would justify extracting it?
2. When a feature needs data across pods (for example a merchant with many shops),
   who decides how it is built, and what does it cost?
3. Which boundary checks run before a merge today, and what do they miss?

## Three risks from our own prototype comparison (handout Part 8)

From [architecture-comparison.md](architecture-comparison.md), measured on our two
room-booking prototypes, not on Shopify:

1. **A side effect can silently go missing.** In our multi-service version, a booking
   made while the notification service was down was saved, but never appeared in the
   confirmation feed, even after the service came back. Nothing retries it.
2. **A dependency that is down makes the user wait.** The same booking took a median of
   about 1 second instead of about 45 ms, because the booking API waits for its 1-second
   timeout before giving up.
3. **Cancelling can leave two components disagreeing.** A cancellation made while the
   notification service was down left the feed still showing the booking as confirmed.

## Final Takeaway

Shopify shows that "monolith" is not a dirty word at scale. It kept one large Rails
application, gave it internal boundaries, and split out services only where a workload
was clearly different (fast read-only storefront pages, sensitive card data). It made
the data layer, not the code, the unit of isolation (pods). For a PM this means: most
features ship inside one codebase, cross-pod and payment features cost more, and the
sources are from 2018 to 2024, so every claim needs a fresh check before a real decision.
