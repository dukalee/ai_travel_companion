# DocentPro: product features and user-facing behaviour (state as of 2026-12-28)

Sources are public pages only. "Vendor" means DocentPro's own claim, not independently tested; the app itself was not installed or used.

## 1. Which features exist

### Takeaway
DocentPro is now positioned as a free "save social posts → map → chat-planned itinerary → book a stay" AI travel concierge. The original audio guide is still there but is a minor item in current marketing.

### Cited Findings
#### Saving places and events
- Accepts Instagram posts/Reels, TikTok, YouTube videos/Shorts, Facebook posts, Google Maps lists and single place links, web pages, screenshots/photos (menus, signs, posters), pasted text — [Share to Save page](https://docentpro.com/spotfetch)
- Extraction reads captions, on-screen text, location tags and, for video, audio; takes "a couple of minutes" — [Share to Save page](https://docentpro.com/spotfetch)
- Events (festivals, markets, exhibitions, pop-ups, concerts) are extracted from posts, web pages and YouTube, not from pasted text or Maps lists; shown in an Event tab with dates and badges such as "Now on", "In 5 days", "Ended" — [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)
- Collections hold saved places on a map; visibility is private, link-only or public; friends can be invited to add — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
#### Planning, chat, concierge
- Chat builds day-by-day, multi-destination itineraries from saved places first, then search; every change is a card the user approves or rejects — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US); [comparison blog (vendor)](https://docentpro.com/blog/best-ai-trip-planner-apps)
- Concierge flags: place closed on the planned day, rain, a night without a stay, flight change. Remembers diet, budget, travel style — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
- Each traveler has a private chat (its changes show for the group); each trip can also have one group chat where DocentPro answers only when a message starts with @DocentPro — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US); [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)
#### Audio guide / Tour Mode
- Current wording: stories about nearby places play as you explore a city on foot — [Mobile app page](https://docentpro.com/mobile-app)
- "Tour Mode" uses location for real-time place information and guide notifications, and is the only case where location is used with the app in the background/closed — [Privacy policy](https://docentpro.com/privacy)
- Public web tour example (Barcelona): walking tour, 5.5 km, 1h 16min travel time, 16 stops; each stop has several narration chapters (e.g. Introduction, architect, Interior Design). Web says the app holds all stops, narrations "in multiple languages", offline maps — [Tour page](https://docentpro.com/docent-groups/barcelonas-architectural-marvels-a-visual-symphony-of-gaudis_Ng)
- April 2025 (older): audio guides in 12 languages; each point of interest split into topics (history, architecture, fun facts), then research → narrative (RAG) → translation → TTS, assembled into per-language playlists (LangGraph map-reduce) — [LangChain case study](https://www.langchain.com/blog/customers-docentpro)
- 2024 (older): launched as "AI Audio tour guide" (Jan 16, 2024) and "Explore the world" (May 31, 2024) — [Product Hunt](https://www.producthunt.com/products/docentpro)
- Older third-party description: "over 100+ tours" (page stamped Dec 14, 2026, but content reflects the audio-guide era) — [OpenTools](https://opentools.ai/tools/docentpro)
#### Maps, sharing, booking
- Trip map shows every day stop by stop and is editable; itinerary sits next to the map by day and destination — [Mobile app page](https://docentpro.com/mobile-app)
- Directions default to Google Maps, KakaoMap selectable; developer said (Oct 20) Naver Map was being added — [App Store reviews](https://apps.apple.com/us/app/id6474295519?see-all=reviews&platform=iphone)
- Invite by link, email or QR code; everyone edits the same trip; trip holds notes, photos, flights, trains, checklist. Friends without the app see the trip on the web first — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519); [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)
- Stays: described in plain language, booked and paid in-app (payments processed by Stripe) — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519); [Privacy policy](https://docentpro.com/privacy)
- Some hotels are not bookable in-app and open the hotel's own site; in-app hotel booking needs an account — [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)
- Tours/tickets through Viator (finishes on Viator's site); travel eSIMs bought, installed and topped up — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US); [comparison blog (vendor)](https://docentpro.com/blog/best-ai-trip-planner-apps)
- No flight booking; no voting; no expense splitting — [comparison blog (vendor)](https://docentpro.com/blog/best-ai-trip-planner-apps); [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)
#### Offline, languages, pricing, platforms, limits
- Free to download; no subscription or premium tier found on any page read — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US); [App Store lookup](https://itunes.apple.com/lookup?id=6474295519&country=us)
- A reviewer (Sep 16) reports no paywall; another (Sep 4) says they would pay when charging starts — [App Store reviews](https://apps.apple.com/us/app/id6474295519?see-all=reviews&platform=iphone)
- Daily limit on how many posts are read for places (number not published) — [comparison blog (vendor)](https://docentpro.com/blog/best-ai-trip-planner-apps)
- App interface language listed: English only — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
- iOS 16.4+, about 149 MB; also lists macOS (M1+) and visionOS; not built for iPad — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519); [comparison blog (vendor)](https://docentpro.com/blog/best-ai-trip-planner-apps)
- Age rating conflicts: 13+ on the store page vs 4+ in Apple's lookup API — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519); [lookup API](https://itunes.apple.com/lookup?id=6474295519&country=us)
- Accounts under age 13 are refused — [Privacy policy](https://docentpro.com/privacy)

### Inferences
- "English only" (app UI) and "multiple languages / 12 languages" (audio narration) probably refer to different things; which narration languages are live today is unconfirmed.
- The only offline claim found is "offline maps" on tour web pages; offline planning or offline audio should not be assumed.
- Revenue is likely booking/affiliate (stays, Viator, eSIM) since the app is free.

### Gaps
- Current audio-guide city count and language list. Search snippets of regional store listings mentioned "150+ cities", "93 cities" and GPS auto-play, but none of the store pages fetched today contained these, so they are unverified and probably old.
- Offline behaviour, audio player controls, whether audio is pre-generated or on demand in the current app.

## 2. User journeys, inputs, outputs, editing and errors (including UI)

### Takeaway
The core loop is Save (share sheet) → Plan (chat with approval cards) → Book. Editing happens by chat or by manual "edit trip"; documented failure points are extraction accuracy, duplicates, and stability.

### Cited Findings
#### A. Save
- 1) Find a post. 2) Share → DocentPro (screenshots/text are added inside the app). 3) Pick or create a collection. 4) Extraction runs in the background and reports places and events counted separately. Output: list plus map pins — [Share to Save page](https://docentpro.com/spotfetch); [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)
- Wrong or missing place: edit or remove in app; events can be removed or reported — [Share to Save page](https://docentpro.com/spotfetch)
- A nameless "montage" video gives nothing to extract — [comparison blog (vendor)](https://docentpro.com/blog/best-ai-trip-planner-apps)
- Saved Instagram/TikTok lists cannot be read; posts are shared one at a time — [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)
- Account: since 1.6.3 (Dec 3-4) the app can be used without an account, saves kept after sign-up; blog says saving works a few times a day before sign-up. The Share to Save FAQ still says a free account is required (conflict) — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519); [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan); [Share to Save page](https://docentpro.com/spotfetch)
#### B. Plan
- Input: where, when, who; link collections to plan from; ask for days. Output: draft as a card → approve, or reject and say what to change — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US); [comparison blog (vendor)](https://docentpro.com/blog/best-ai-trip-planner-apps)
- Follow-up edits by asking (add a stop, move things) — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
- Manual editing: reordering within a day needs "edit trip"; moving a stop to another day is a separate page (user report, Oct 15) — [App Store reviews](https://apps.apple.com/us/app/id6474295519?see-all=reviews&platform=iphone)
- From an event you can add it to a trip day; the picker warns if the day is outside the event dates — [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)
- Event dates come from the post unless checked against the official site, and the app says so — [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)
#### C. Book
- A night without a hotel is flagged with a button to find a stay; booking is added to the trip on the right nights — [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan); [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
#### D. On-the-go / audio
- Ask chat about what is around you (message can carry your location, stored in history); Tour Mode gives notifications; audio stories play as you walk — [Privacy policy](https://docentpro.com/privacy); [Mobile app page](https://docentpro.com/mobile-app)
- "What to do with a few free hours" returns ideas and bookable tours — [Mobile app page](https://docentpro.com/mobile-app)
#### UI/GUI observed
- Redesigned tab bar with Chat in the center and a "Meet For You" home feed (1.6.3/1.6.4); multiple chats per trip (1.6.0/1.6.1); resume trip chat from itinerary, QR invites (1.6.8, Dec 24); group chat and events (1.6.5, Dec 13) — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519); [lookup API](https://itunes.apple.com/lookup?id=6474295519&country=us)
- Views referenced: Trip tab, collections with category filter bar, map, Event tab, approval cards — [App Store reviews](https://apps.apple.com/us/app/id6474295519?see-all=reviews&platform=iphone); [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US); [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)
- Web side: trending destinations and public collections (e.g. a 928-place Korea collection), public tour pages — [Home](https://docentpro.com/); [comparison blog (vendor)](https://docentpro.com/blog/best-ai-trip-planner-apps); [Tour page](https://docentpro.com/docent-groups/barcelonas-architectural-marvels-a-visual-symphony-of-gaudis_Ng)
#### Permissions and data
- Declared: tracking identifiers/usage data; name, email, IDs linked to user; may use location when not open. Policy says location is not shared for advertising/analytics — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519); [Privacy policy](https://docentpro.com/privacy)

### Inferences (implied tools/requests for a rebuild; not documented by the vendor)
- Requests: share-sheet ingest (URL/image/text); "plan N days in X from these collections"; "add/move/remove stop"; "find a stay for night N"; "what is near me"; "what can I do in 3 hours"; "tell me about this place" (audio).
- Tools: caption/OCR/speech extraction, place resolution and dedup (Maps data), event date verification, itinerary clustering/route ordering, opening-hours and weather and flight monitors, hotel booking, Viator, eSIM, TTS, geofencing, approval-gated trip mutation, preference memory.
- The April 2025 case study confirms four domain agents (attractions, restaurants, hotels, activities) reused by planner and chat, K-Means geographic clustering, route reordering, and filtering of hallucinated/closed places ([LangChain](https://www.langchain.com/blog/customers-docentpro)). It predates the current concierge features, so the current architecture may differ.

### Gaps
- Screen-by-screen onboarding, visual design details, empty/error messages, booking cancellation/refund flow, notification wording. No help center beyond a 5-question [FAQ](https://docentpro.com/faqs); [Terms](https://docentpro.com/terms) (last updated 2024-12-31) say nothing about bookings or refunds in the excerpts read.

## 3. Store listings, release notes, user reviews

### Takeaway
Ratings are good but small in number; recurring complaints are extraction accuracy, ease of use, crashes/slowness, sharing problems (mid-2026), forced updates, and trip/flight editing friction. Releases come every few days.

### Cited Findings
- US App Store 4.69 from 86 ratings, v1.6.8 (2026-12-24), first released 2023-12-22 — [lookup API](https://itunes.apple.com/lookup?id=6474295519&country=us)
- UK App Store 4.4 from 14 ratings — [UK App Store](https://apps.apple.com/gb/app/docentpro/id6474295519)
- Google Play 4.6 from 110 reviews, 10K+ downloads, updated Dec 24, 2026 — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
- Release history: Sep feed redesign and collection search/sort; 1.5.37 (Oct 24) stay search by name; 1.6.0-1.6.1 (Nov 14/27) eSIM, book stays from itinerary; 1.6.3-1.6.4 (Dec) guest use; 1.6.5 group chat, events, transport/stay and best-day suggestions — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
#### Google Play reviews (2026)
- Dec 25, 3★: location accuracy questionable, must double-check, hard to use — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
- Dec 20, 4★: same place saved twice; no duplicate detection — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
- Sep 21, 4★: wants multi-select moves and custom/colour categories. Sep 12, 5★: easy, finds addresses including Seoul — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
- Sep 8, 2★: place identified but save button greyed out. Aug 27, 2★: one video gave 7 places, none correct. Aug 8, 1★: very slow, laggy — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
- Aug 23 3★ and Jul 26 4★: could not share a trip; Jul 26 also: AI trouble adding flights/hotels, pushes booking through AI, assumes 3-digit flight numbers — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
- Jul 20, 4★: filter bar unclickable, extraction errors, sharing broken (edit: some fixed). Apr 28, 2★: crashed and stuck on save page after about 20 videos — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
- Positive: Oct 15 5★ (events, many categories, collaboration); Aug 15 5★ (works for locations in China); Jul 30 and Aug 17 ask for Google Maps saved-pin import / export — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US)
#### App Store reviews (year not shown on most; likely 2026)
- Sep 4: forced updates disrupt use on poor connections; no web access. Developer said release timing is a priority — [App Store reviews](https://apps.apple.com/us/app/id6474295519?see-all=reviews&platform=iphone)
- Oct 15: Trip view opens about a week before today (developer: bug being fixed); wants more map apps and easier reordering; opening hours can be wrong outside Google data — [App Store reviews](https://apps.apple.com/us/app/id6474295519?see-all=reviews&platform=iphone)
- UK: Oct 17 buggy, repeated "Invite a friend" prompt; Oct 4 not user-friendly; Nov 22 praises saving from Reels — [UK App Store](https://apps.apple.com/gb/app/docentpro/id6474295519)
- Developer replies to reviews and describes itself as a small early-stage startup — [App Store reviews](https://apps.apple.com/us/app/id6474295519?see-all=reviews&platform=iphone)
#### Older audio-guide feedback
- About 2025 or earlier: audio guides only for top sights in major cities; wanted in-app turn-by-turn — [Product Hunt](https://www.producthunt.com/products/docentpro)
- Homepage testimonials praise the walking-tour-guide feel (undated, vendor-selected) — [Home](https://docentpro.com/)

### Inferences
- Play reviews reporting broken sharing predate the Dec group-chat/QR releases; current status unknown.

### Gaps
- Apple's review RSS returned no entries (US, KR, GB, CA, AU), so iOS reviews are only those shown on store pages. No Reddit or independent hands-on review found.

## 4. Company and comparison

### Takeaway
DocentPro Inc. is a small, early-stage Bay Area startup. It competes on "plan from your own saves" across iOS and Android, and lacks flights, voting and expense splitting.

### Cited Findings
- DocentPro Inc., 245 Santa Clara St, Brisbane, CA 94005; support@docentpro.com — [Google Play](https://play.google.com/store/apps/details?id=com.docentpro.mobile&hl=en_US); [Privacy policy](https://docentpro.com/privacy)
- docentpro.ai 301-redirects to docentpro.com — [docentpro.ai](https://docentpro.ai)
- Founder/CEO listed as Jake (Sangil) Jeong; pre-seed, 1-10 employees (read via search summary only; Crunchbase page returned 403) — [Crunchbase](https://www.crunchbase.com/organization/docentpro); [hiring post](https://kowork.kr/en/post/9301)
- X account @docentpro_sf describes an AI travel companion, San Francisco (search summary; visible posts dated 2025). Site footer now links Instagram docentpro_ai and TikTok docentpro — [X](https://x.com/docentpro_sf); [Home](https://docentpro.com/)
- Vendor comparison (Nov 2026): Mindtrip = chat booking incl. flights, iPhone/web; Layla = human advisor books; Wanderlog = best collaboration and budgets; ChatGPT = research, no trip map/booking advertised — [comparison blog (vendor)](https://docentpro.com/blog/best-ai-trip-planner-apps)
- Vendor comparison (Dec 2026): Stasht also finds events; Plotline (iPhone) keeps creator tips, Premiere $9.99/month US; Rhyme and Strollio also plan from saves — [travel-videos blog (vendor)](https://docentpro.com/blog/best-apps-to-turn-travel-videos-into-a-trip-plan)
- Group planners: Pilot (votes), TripIt (email-forwarded itineraries) — [group blog (vendor)](https://docentpro.com/blog/best-apps-to-plan-a-group-trip-with-friends)

### Inferences
- The product pivoted from audio tour guide (2024) to planner (2025) to social-save concierge (SpotFetch launched May 15, 2026 per [Product Hunt](https://www.producthunt.com/products/docentpro)).

### Gaps
- Funding amount, team size today, user numbers beyond the Play download band. Competitor claims come only from DocentPro's blog and were not independently verified.
