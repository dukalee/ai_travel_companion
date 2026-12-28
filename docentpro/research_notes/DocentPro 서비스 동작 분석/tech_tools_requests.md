# DocentPro: technology, tools and requests (as of 2026-12-28)

Scope: public pages only. No DocentPro API endpoint was called, no account was created, no audio or app file was downloaded. Labels used below: **[C]** = confirmed by a cited public source; **[I]** = inferred from evidence; **[P]** = my proposed design, not DocentPro's internals.

## 1. What is published about the architecture (agents, LangGraph, clustering, routing, filtering, RAG, translation, TTS)

### Takeaway
The only technical publication found is a short (3 min) LangChain customer story from April 2025: LangGraph + LangSmith, four domain agents, K-Means clustering, route reordering, closed/hallucinated-place filtering, and a map-reduce audio-guide pipeline (research → narrative with RAG → translation → TTS) in 12 languages. The product has since moved to "save places from social posts, plan in chat, book" and the article predates that.

### Cited Findings
- [C] Modular multi-agent system on LangGraph and LangSmith, mixing LLM creativity with deterministic logic; agents reusable across trip planning and real-time chat — [LangChain case study, 2025-04-29](https://www.langchain.com/blog/customers-docentpro)
- [C] Planner is split into four domains, each with its own agent: attractions, restaurants, hotels, activities. Example: the Restaurant Research Agent serves both the trip planner and the chat assistant ("where to eat nearby") — [LangChain case study, 2025-04-29](https://www.langchain.com/blog/customers-docentpro)
- [C] Guardrails: K-Means clustering to group POIs geographically; route reordering to reduce travel; filtering out hallucinated or closed places; LLM-written explanation for each recommendation — [LangChain case study, 2025-04-29](https://www.langchain.com/blog/customers-docentpro)
- [C] LangSmith is used to trace every LangGraph run, find failures, see how users interact, and replay sessions — [LangChain case study, 2025-04-29](https://www.langchain.com/blog/customers-docentpro)
- [C] Audio guides started as a custom RAG pipeline, hard to maintain with 12 languages and more places; ported to LangGraph in two days as a map-reduce workflow. Each POI is split into topics (history, architecture, fun facts); each topic goes research → narrative generation (RAG) → translation → TTS; outputs are aggregated into per-language audio playlists — [LangChain case study, 2025-04-29](https://www.langchain.com/blog/customers-docentpro)
- [C] The article has two images, both app UI screenshots, **not architecture diagrams**: [a day-by-day itinerary map](https://cdn.prod.website-files.com/65c81e88c254bb0f97633a71/69cbab8a0f5dd76f29a46673_docentpro---k-means.png) and [an audio player](https://cdn.prod.website-files.com/65c81e88c254bb0f97633a71/69cbab8a0f5dd76f29a4666f_Screenshot-2025-04-13-at-2.37.17-PM.jpeg) (both viewed)
- [C] Public tour pages expose their data as embedded JSON: a tour group (name, description, city, country, groupType `tour_walking`, distance, durationMin, bounds, overviewPath polyline, signals) → targets/POIs (lat, lng, photos with copyright) → per-language narrative lists → narratives (title = topic, content, content_ssml, voice_url, voice_duration, file_size, status, order, voice_name, timeline) — [public NYC tour page, page source](https://docentpro.com/docent-groups/new-york-city-a-full-day-of-iconic-landmarks-1_Mzc)
- [C] Narrations are per-topic MP3s on AWS S3 (path pattern `narrative_audios/<id>/<voice_name>.mp3`); the NYC and Amsterdam samples carry voice_name `en-US-Studio-Q`; `content_ssml` was null and `timeline` empty where checked — [public NYC tour page, page source](https://docentpro.com/docent-groups/new-york-city-a-full-day-of-iconic-landmarks-1_Mzc); [Amsterdam tour](https://docentpro.com/docent-groups/amsterdams-artistic-odyssey-a-journey-through-masterpieces-a_NTQ)
- [C] `en-US-Studio-Q` is a Google Cloud Text-to-Speech Studio voice name — [Google Cloud TTS voice list](https://docs.cloud.google.com/text-to-speech/docs/list-voices-and-types)
- [C] POI photos are served from CloudFront under paths containing Google Place IDs (`place_photos_new/ChIJ…`), with "Provided by Google" or contributor credits — [public NYC tour page, page source](https://docentpro.com/docent-groups/new-york-city-a-full-day-of-iconic-landmarks-1_Mzc)
- [C] A third-party case-study directory repeats the same story (LangChain/LangGraph, 12 languages, 2-day port; team size 1–10) and adds no independent detail visible without unlocking — [Context Windows](https://www.contextwindows.ai/case-study/docentpro-travel-planning)

### Inferences
- [I] The sample audio guides were synthesized with Google Cloud TTS (voice naming + Google Places data). This covers those tours only; other languages or newer content may use another engine.
- [I] Stop titles such as "Introduction / Entertainment Hub / Historical Significance" match the article's topic fan-out: one LLM text and one audio file per topic.
- [I] Audio is pre-generated and stored, not synthesized at play time.
- [I] Google Place ID is probably the POI key that links photos and data.

### Gaps
- Not published: LLM vendor/model, embedding model, vector store, RAG corpus/research sources, translation engine, graph topology/state schema, supervisor vs. router design, K-Means parameters, route-reordering algorithm, how closed places are detected, hosting/backend language.
- No founder talk, engineering blog, job post or company GitHub repository found (web and GitHub repository search). DocentPro's [blog](https://docentpro.com/blog) has travel and marketing posts only.
- Whether the 2025 architecture still runs behind the late-2026 product is unknown.

## 2. Which third-party services are named or visible

### Takeaway
The privacy policy names analytics, auth, maps and payment vendors (Mixpanel, Sentry, Firebase, Branch, Meta, Google Maps Platform, Mapbox, Stripe, Google sign-in) but no LLM, TTS, translation or hotel provider. Viator (tours) is named in store listings; an eSIM vendor and hotel supplier are not named anywhere found.

### Cited Findings
| Area | Service | Evidence |
|---|---|---|
| Product analytics, session replay (id, email, name, device, activity) | Mixpanel [C] | [Privacy policy, updated 2026-12-19](https://docentpro.com/privacy) |
| Crash/error reporting | Sentry [C] | [Privacy policy, updated 2026-12-19](https://docentpro.com/privacy) |
| Auth, push, app analytics, crash reporting | Google Firebase [C] | [Privacy policy, updated 2026-12-19](https://docentpro.com/privacy) |
| Deep links, install attribution | Branch [C] | [Privacy policy, updated 2026-12-19](https://docentpro.com/privacy) |
| Ad measurement (iOS only with ATT permission) | Meta [C] | [Privacy policy, updated 2026-12-19](https://docentpro.com/privacy) |
| Maps | Google Maps Platform **and** Mapbox [C] | [Privacy policy, updated 2026-12-19](https://docentpro.com/privacy) |
| Payments (all payment data stored there) | Stripe [C] | [Privacy policy, updated 2026-12-19](https://docentpro.com/privacy) |
| Social sign-in | Google [C] | [Privacy policy, updated 2026-12-19](https://docentpro.com/privacy) |
| Tours and tickets | Viator [C] | [Google Play listing, updated 2026-12-24](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US&gl=US); [App Store](https://apps.apple.com/us/app/docentpro/id6474295519) |
| Web tags on tour pages | Google Analytics/Tag Manager, LinkedIn Insight, Facebook, Mixpanel, Branch [C] | [public NYC tour page, page source](https://docentpro.com/docent-groups/new-york-city-a-full-day-of-iconic-landmarks-1_Mzc) |
| Media storage/CDN | AWS S3 (us-east-1), CloudFront [C] | [public NYC tour page, page source](https://docentpro.com/docent-groups/new-york-city-a-full-day-of-iconic-landmarks-1_Mzc) |
| Web framework | Next.js with SSR, i18n [C] | [llms.txt](https://docentpro.com/llms.txt) |
| Agent framework/observability | LangGraph, LangSmith [C, 2025] | [LangChain case study, 2025-04-29](https://www.langchain.com/blog/customers-docentpro) |
| TTS | Google Cloud TTS [I, from voice name] | [public NYC tour page, page source](https://docentpro.com/docent-groups/new-york-city-a-full-day-of-iconic-landmarks-1_Mzc) |
| Directions handoff | "Open in Google Maps" with an option to choose another app; a developer reply says KakaoMap is offered and Naver Map is being added [C] | [App Store](https://apps.apple.com/us/app/docentpro/id6474295519) |

- [C] Data collected per policy: email, username, password, name, photo, gender, date of birth, home city, travel preferences (also learned from chats), device and usage data, approximate IP location, bookings, eSIM purchases, uploaded photos/videos — [Privacy policy, updated 2026-12-19](https://docentpro.com/privacy)
- [C] Location: used for home city, nearby places, chat questions about surroundings, and real-time place info and guide notifications in "Tour Mode"; chat messages can store the sender's location in history; not collected in the background outside Tour Mode; not shared for ads or analytics — [Privacy policy, updated 2026-12-19](https://docentpro.com/privacy)
- [C] Play data safety: shares app interactions and crash logs (analytics); collects name, email, user IDs, in-app messages, device IDs; encrypted in transit; deletion on request. Location is not listed — [Play data safety](https://play.google.com/store/apps/datasafety?id=com.docentpro.mobile&hl=en)
- [C] Apple privacy labels: identifiers and usage data used to track; email, name, user ID linked; diagnostics not linked — [App Store](https://apps.apple.com/us/app/docentpro/id6474295519)
- [C] Terms (last updated 2024-12-31) name no map, AI or booking provider; public content can be put in sitemap.xml and its metadata shared with unnamed third parties for discovery — [Terms](https://docentpro.com/terms)

### Inferences
- [I] The policy describes location use while neither store label (as read) lists location; this may be how the stores treat ephemeral data, or an inconsistency. Do not copy their labels without checking your own data flows.
- [I] Background location "only in Tour Mode" suggests the app watches GPS during a tour and raises a notification near a stop.
- [I] "Social media APIs" in llms.txt ([C] that the phrase is there) does not say which APIs or whether any scraping is used.

### Gaps
- Not named anywhere found: LLM, TTS, translation, speech-to-text/OCR, hotel inventory supplier, eSIM supplier, weather source, flight-status source.

## 3. Per feature: tools, data and client–server requests (plus UI notes)

### Takeaway
The user-visible features are well documented; the client–server contract is not published at all, so every endpoint below is a proposal. Two constraints matter for a rebuild: Google Places/Routes content may not be used with a non-Google map, and OpenAI's `/v1/audio/speech` TTS models shut down on **2027-01-06**, nine days from today.

### Cited Findings
**Features confirmed**
- Save from Instagram, TikTok, YouTube, Facebook posts, Google Maps lists/place links, any web page, screenshots/photos, pasted text; reads captions, on-screen text, location tags, and video audio; results usually within a couple of minutes, shown as list + map; user can edit/remove; accuracy not guaranteed; free account required — [SpotFetch page](https://docentpro.com/spotfetch)
- Events (pop-ups, festivals, exhibitions) are extracted too; collections are public/link-only/private with friend invites; public per-post place guides — [llms.txt](https://docentpro.com/llms.txt)
- Chat builds a day-by-day plan from saved places plus searched places; every change is a card the user approves; multi-destination; private chat per traveller, shared trip edits; invite by link/email; notes, photos, flights, trains, checklist — [Google Play listing, updated 2026-12-24](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US&gl=US)
- Concierge flags: place closed on the planned day, rain, a night without a stay, flight change; remembers diet, budget, travel style — [Google Play listing, updated 2026-12-24](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US&gl=US)
- Stays: described in natural language, booked and paid in app, added to the trip on the right nights; tours via Viator; travel eSIM purchase and top-up — [Google Play listing, updated 2026-12-24](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US&gl=US)
- Audio guide: stories about nearby places while walking — [Mobile app page](https://docentpro.com/mobile-app). The current store descriptions read ([Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US&gl=US), [App Store](https://apps.apple.com/us/app/docentpro/id6474295519)) do not mention it, so it is no longer the headline feature.
- App listing language: English only — [App Store](https://apps.apple.com/us/app/docentpro/id6474295519)
- A Product Hunt review said audio guides covered only top sights in major cities and asked for in-app turn-by-turn directions — [Product Hunt](https://www.producthunt.com/products/docentpro). A Play review (2026-12-20) says re-shared places create duplicates, another (12-25) questions extraction accuracy — [Google Play listing, updated 2026-12-24](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US&gl=US)

**UI/GUI observed**
- [C] Directions are handed off to external map apps (Google Maps by default, KakaoMap selectable; developer reply to a user review) — [App Store](https://apps.apple.com/us/app/docentpro/id6474295519)
- [C] Itinerary screen: full-width map on top with numbered pins per day joined by lines, one highlighted colour for the selected day and grey for others, "All Days" toggle; bottom sheet with city title, "Detail View" switch, date chips, edit and AI (sparkle) buttons, numbered stop list with thumbnail and category; share and recentre buttons on the map — [screenshot](https://cdn.prod.website-files.com/65c81e88c254bb0f97633a71/69cbab8a0f5dd76f29a46673_docentpro---k-means.png) (2025)
- [C] Audio player: large POI photo, info / speed (1.0x) / transcript-like document icon, POI name + topic title, seek bar, previous/next, ±5 s, pause; "Stories" list of topics with duration — [screenshot](https://cdn.prod.website-files.com/65c81e88c254bb0f97633a71/69cbab8a0f5dd76f29a4666f_Screenshot-2025-04-13-at-2.37.17-PM.jpeg) (2025)
- [C] Web tour page: distance, travel time, stop count, stop list with "View on map", per-stop narration topics, app download call to action — [public NYC tour page, page source](https://docentpro.com/docent-groups/new-york-city-a-full-day-of-iconic-landmarks-1_Mzc)

**API facts for the tools**
- [C] Google Routes: up to 25 intermediate waypoints per computeRoutes — [reference](https://developers.google.com/maps/documentation/routes/reference/rest/v2/TopLevel/computeRoutes); `optimizeWaypointOrder` returns `optimizedIntermediateWaypointIndex`, not with `TRAFFIC_AWARE_OPTIMAL` or via points, billed at Pro SKU — [waypoint optimization](https://developers.google.com/maps/documentation/routes/opt-way)
- [C] Places `businessStatus`: OPERATIONAL, CLOSED_TEMPORARILY, CLOSED_PERMANENTLY, FUTURE_OPENING (plus unspecified) — [Places reference](https://developers.google.com/maps/documentation/places/web-service/reference/rest/v1/places); `regularOpeningHours` is an Enterprise-tier field — [data fields](https://developers.google.com/maps/documentation/places/web-service/data-fields)
- [C] Maps service terms: no Places or Routes content with a non-Google map (§15.2, §20.2); lat/lng cache max 30 consecutive days; Place IDs may be stored — [service terms](https://cloud.google.com/maps-platform/terms/maps-service-terms); [Places policies](https://developers.google.com/maps/documentation/places/web-service/policies)
- [C] Photo names cannot be cached; author attribution must be displayed — [Place Photos](https://developers.google.com/maps/documentation/places/web-service/place-photos)
- [C] OpenAI: `tts-1`, `tts-1-hd`, `gpt-4o-mini-tts` shut down 2027-01-06 (replacement `gpt-realtime-2.1-mini`, Realtime API only, output may not match text word for word); `whisper-1`, `gpt-4o-transcribe` family and `/v1/audio/translations` shut down 2027-02-26 (replacements include `gpt-transcribe`) — [deprecations](https://developers.openai.com/api/docs/deprecations)
- [C] OpenAI requires telling end users a TTS voice is AI-generated — [TTS guide](https://developers.openai.com/api/docs/guides/text-to-speech)
- [C] LangGraph `Send` fans out parallel workers whose outputs merge into shared state (fits the topic map-reduce) — [LangGraph docs](https://docs.langchain.com/oss/python/langgraph/workflows-agents)
- [C] Geofence limits: 20 regions per app on iOS, 100 on Android — [Expo Location](https://docs.expo.dev/versions/latest/sdk/location/), [Apple](https://developer.apple.com/library/archive/documentation/UserExperience/Conceptual/LocationAwarenessPG/RegionMonitoring/RegionMonitoring.html)
- [C] Viator Partner API has product search and availability check; real-time availability needs higher than basic access — [docs](https://docs.viator.com/partner-api/technical/), [access levels](https://partnerresources.viator.com/travel-commerce/levels-of-access/)

**Tools per feature [P] (all rows are proposals)**
| Feature | Tools / external APIs | Data stored |
|---|---|---|
| Sign-in, profile | Firebase Auth or equivalent | user, preferences (diet, budget, style) |
| Save from link/image/text | share extension; `fetch_post(url)` via official oEmbed/APIs where allowed; `ocr_image` (vision LLM); `transcribe_audio`; `extract_places` (LLM structured output); `resolve_place` (Places Text Search) | source, extraction job, place, collection_item (dedupe on place_id) |
| Trip planning | `search_places`, `place_status`, `cluster_by_day` (scikit-learn K-Means, k = days), `order_stops` (Routes optimization or nearest-neighbour + 2-opt), `explain_stop` | trip, day, stop, leg |
| Chat edits | supervisor + domain agents; `propose_change` → LangGraph interrupt → apply on approval | thread, checkpoint, change_card |
| Concierge alerts | scheduled job; Places hours/status; weather API; flight-status API; stay-gap rule | alert, notification token |
| Stays | hotel affiliate/booking API (vendor to be chosen); Stripe if merchant | stay_offer, booking |
| Tours, eSIM | Viator Partner API; an eSIM reseller API | product ref, order |
| Audio guide | `research_poi` (licensed/open sources), RAG, `translate`, `tts`, object storage + CDN | tour, poi, narrative(topic, lang, text, audio_url, duration) |
| Tour Mode | background location, geofences (rotate nearest ≤20), local notification, offline cache | visit log (on device) |
| Ops | LangSmith tracing, Sentry, product analytics | traces, events |

**Client–server requests [P] (not DocentPro's API)**
| Request | Input | Output |
|---|---|---|
| POST /captures | {url \| image_upload_id \| text, collection_id?} | 202 {job_id} |
| GET /captures/{job_id} (or push) | job_id | {status, places[{place_id, name, lat, lng, category, confidence, source}], events[]} |
| GET/POST/PATCH /collections | name, visibility, member ids, place ids | collection with places |
| POST /trips | {destinations[], dates, travellers, preferences, collection_ids[]} | {trip_id, run_id} |
| GET /trips/{id}/runs/{run_id}/events (SSE) | run_id | progress, partial days, final itinerary |
| GET /trips/{id} | id | days[{date, stops[{place_id, order, time, explanation}], polyline}] |
| POST /trips/{id}/chat (SSE) | {message, location?} | text deltas, change_cards[{card_id, diff, reason}] |
| POST /change-cards/{id}/decision | {approve \| reject} | updated trip revision |
| POST /trips/{id}/members | {email \| link role} | invite |
| GET /trips/{id}/alerts | id | [{type: closed \| rain \| no_stay \| flight, stop_ref, suggestion_card_id}] |
| POST /stays/search | {trip_id, night, query_text, guests} | offers[{offer_id, name, price, currency, cancel_policy}] |
| POST /stays/book | {offer_id, guest info, idempotency_key} | {booking_id, status, payment client secret} |
| GET /activities?trip_id | dates, location | Viator-backed products with booking link |
| GET /tours, GET /tours/{id}?lang | city or location | stops + narratives + audio URLs + durations |
| POST /tours/generate | {poi_ids[], languages[], topics[]} | job_id (map-reduce graph) |
| POST /devices | push token, locale | ok |

**Suggested graphs [P]**
- Planning: parse request → fan out (attractions, restaurants, hotels, activities) → resolve against Places and drop closed/unmatched → K-Means by day → order stops → write explanations → approval.
- Audio: POI → pick topics → `Send` per (topic) research → grounded script → `Send` per language translate → TTS → assemble playlist.

### Inferences
- [I] For a Python LangGraph rebuild that uses Google Places, render with Google Maps; using Mapbox (as DocentPro also lists) requires a different POI source for that view. How DocentPro separates the two is not published.
- [I] With an OpenAI key, do not build on `/v1/audio/speech` with the models above; put TTS behind an interface (Google Cloud TTS is one alternative, or the Realtime replacement, checking text fidelity). Speech-to-text should target `gpt-transcribe`.
- [I] Plain K-Means does not balance stops per day or respect opening hours; add a capacity/time-window pass.
- [I] A production build should add rights checks for social-post ingestion; platform terms were not reviewed here.

### Gaps
- DocentPro's real endpoints, payloads, job/queue design, mobile framework, offline behaviour, Tour Mode trigger radius and pricing are unpublished or not found.
- The 12-language claim is from 2025; language availability today could not be verified (sample pages checked show English only). Older store text citing 150+ cities / 93 cities appeared only in search summaries and was not verified.
- Offline maps/audio are claimed by secondary listings and search summaries only; not confirmed on current official pages.
- TikTok/Instagram data-access terms and weather/flight/eSIM/hotel vendor APIs were not researched.
