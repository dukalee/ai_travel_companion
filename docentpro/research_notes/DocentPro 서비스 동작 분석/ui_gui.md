# DocentPro UI/GUI research (mobile app and website)

Research date: 2026-12-28. Legend: **[Seen]** = viewed as an image or video frame; **[Text]** = from page text or alt text only (no pixels seen); **[Unverified]** = not observed.

**Source limits**
- Claude in Chrome refused navigation to docentpro.com and play.google.com ("Navigation to this domain is not allowed"). Website layout/colors and Google Play screenshots are therefore [Unverified]; their content here comes from text fetches only.
- Seen visuals: 7 App Store screenshots (marketing composites, some phones tilted), 2 app screenshots in the LangChain article (older, 2025 UI), and frames of one official YouTube Short.
- docentpro.ai redirects to docentpro.com (fetch of https://docentpro.ai).

## Which screens exist?

### Takeaway
Screens seen: saved-places collection on a map, share-to-save overlays, trip itinerary (map + bottom sheet with day chips), multi-city itinerary, explore/audio-tour map, audio guide player, stays search/results, and trip chat (empty and conversation). No home feed, trip setup form, place detail, or profile screen was seen.

### Cited Findings
| # | Screen | Status | Source |
|---|---|---|---|
| 1 | Share sheet entry from Instagram/TikTok/YouTube post | [Seen] (mock post) | [DocentPro Short](https://www.youtube.com/shorts/wdAbSkL5yBk) |
| 2 | "Analyzing…" overlay and "found 44 places!" confirmation | [Seen] | [DocentPro Short](https://www.youtube.com/shorts/wdAbSkL5yBk) |
| 3 | Collection map + place list | [Seen] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519), [DocentPro Short](https://www.youtube.com/shorts/wdAbSkL5yBk) |
| 4 | Save-to-collection sheet | [Text] | [spotfetch page](https://docentpro.com/spotfetch) |
| 5 | Trip itinerary (map, day chips, stop list) | [Seen] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519), [LangChain blog](https://www.langchain.com/blog/customers-docentpro) |
| 6 | Multi-city itinerary (route bar, day cards, stays) | [Seen] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 7 | Explore / audio-tour walking map | [Seen] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 8 | Audio guide player + "Stories" list | [Seen] | [LangChain blog](https://www.langchain.com/blog/customers-docentpro) |
| 9 | Stays search and results (Discover / Stays / Activities) | [Seen] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 10 | Trip chat, empty and conversation states | [Seen] | [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) |
| 11 | Home, trip setup form, place detail, profile, login/onboarding, booking checkout, eSIM, checklist, invite/QR | [Unverified] | — |

- Onboarding of a plan is conversational: the user tells the chat where, when and who, and it builds a day-by-day plan from saved places. [Text] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
- Trips support friends invited by link, email or QR code, plus notes, photos, flights, trains and a checklist. [Text] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
- Version 1.6.8 notes: QR invites for trips, Collections and chats; resume the trip chat from the itinerary. [Text] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
- No web app was found: an App Store reviewer states there is no web access, only app access. Web "Get App" / "Start Planning" buttons point to an app link (link.docentpro.com). — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519), [docentpro.com](https://docentpro.com/)

### Inferences
- There is probably no trip-setup wizard; the chat appears to be the setup surface (based on the listing's "How it works" steps).

### Gaps
- Home, profile, place detail and settings were in none of the viewed media. A search summary mentioned a version note about a "Profile and You Page" split, but I did not see that note on a page, so treat it as unverified.

## What controls are on each screen and where do they lead?

### Takeaway
The recurring pattern is a full-width map with floating square/round buttons over a draggable white bottom sheet, a 4-icon unlabeled bottom tab bar (map-like, search, AI sparkle, suitcase), and AI entry points ("Ask AI" / sparkle button). Destinations are mostly inferred from icons; I could not tap through the app.

### Cited Findings

**Bottom tab bar** [Seen]: four unlabeled icons: map/card-like square, magnifier, double sparkle, suitcase. The sparkle tab is highlighted (pale green) on the chat screen; the magnifier on the stays screen. — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) (screenshot "From Planning To Last-Minute Recommendations")

**Trip itinerary, current** [Seen] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) (screenshot "Get your AI travel Companion")
- Over map: list/menu button top-left; circular-arrow icon, share, and "Edit" top-right.
- Map: numbered green pins, route lines, one orange pin.
- Sheet: city title ("San Francisco"), "Detail view" toggle, day chips (selected = green), "✦ Ask AI" pill, date header with weekday, numbered stops with thumbnail, name, category; headphone badge on thumbnails that have audio.

**Trip itinerary, 2025 version** [Seen] — [LangChain blog](https://www.langchain.com/blog/customers-docentpro)
- Over map: back chevron top-left; locate and share top-right; "All Days" toggle above the sheet.
- Pins numbered per day with date labels (May 15, 16, 17); active day dark green, other days grey.
- Sheet: city title, "Detail View" toggle, day chips (selected = black), edit button, sparkle button, "May 17 | Saturday", numbered stop rows.

**Multi-city itinerary** [Seen] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) (screenshot "See it Mapped & Ready")
- Over map: menu top-left; share, locate, "⋯" top-right. Lettered city pins A–F joined by lines.
- "Routes" bar with city letter, city name, date chips, next city.
- City header "London · Mar 21 - Mar 22" with ⋮; "Day 1 · Mar 21" card with ⋯ and collapse chevron; "Stay at <hotel>" rows with purple bed icon; numbered stops; distance between stops ("1.9 mi"); two floating buttons: sparkle (AI) and green "+".

**Explore / audio tour map** [Seen] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) (screenshot "Plug in & explore")
- Green route with numbered markers and dark name labels; round dark button top-left (appears to read "×1", meaning unverified); locate and layers buttons right; bottom "Destinations" horizontal cards with rank, photo, rating, category, headphone button.
- Headline copy promises hands-free stories; the mobile page says location-based stories play while you walk. [Text] — [mobile-app page](https://docentpro.com/mobile-app)

**Audio guide player** [Seen] — [LangChain blog](https://www.langchain.com/blog/customers-docentpro)
- Modal sheet header: ⓘ, playback speed "1.0x", document icon (likely transcript), ✕ close.
- Large POI photo; drag handle; POI name ("Golden Gate Bridge"); story title ("Symbol of San Francisco").
- Green scrubber, elapsed 00:06 / total 01:11.
- Transport: previous, 5-second jump, pause, 5-second jump, next.
- "Stories" list: thumbnail, title, approximate duration, play/pause per row. Seen titles: Introduction, Symbol of San Francisco, International Orange.
- The article says audio guides are multilingual (12 languages), built per topic (history, architecture, fun facts). [Text] — [LangChain blog](https://www.langchain.com/blog/customers-docentpro). No language picker was seen.

**Collection (saved places)** [Seen] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519), [DocentPro Short](https://www.youtube.com/shorts/wdAbSkL5yBk)
- Over map: back, share, locate, "⋯". Category-icon pins (coffee cups); selected pin orange with name label.
- Sheet: collection title ("Tokyo cafes"), privacy + item count ("Private · 10 items"), description; rows with thumbnail, name, ★ rating (count), category, source handle with Instagram icon, bookmark and "+" buttons; green "+" floating button.
- Collections can be private, link-only or public. [Text] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)

**Share-to-save flow** [Seen] — [DocentPro Short](https://www.youtube.com/shorts/wdAbSkL5yBk)
- Social post → share button → full-screen overlay with logo, scrolling detected place names, banner "DocentPro is analyzing…" → solid green screen "found 44 places!" → collection map.
- Other inputs: Facebook, Google Maps lists, web pages, screenshots, pasted text. [Text] — [spotfetch page](https://docentpro.com/spotfetch), [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
- Note: the dark "Saved / Collections" list and dark Google Maps list at the start of the Short illustrate Instagram/Google Maps, not DocentPro.

**Stays / search** [Seen] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519) (screenshots 3 and "Say what's On your mind")
- Hero photo "Find Your Perfect Stays"; segmented Discover | Stays | Activities; location, dates, guest count; ✦ natural-language request field; sort and filter buttons; removable chips ("4, 5 Stars ✕", "Breakfast Included", "Luggage storage"); result card with photo, "+" and bookmark, tags (including an AI "✦ Walkable location" tag), name, rating, stars, price per night; floating green "Map" pill.

**Chat** [Seen] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
- Header: trip thumbnail + trip name ("Business trip to P…").
- Empty state: circular destination photo, "Adventure awaits—ask away!", horizontally scrolling suggestion chips (restaurants, landmarks, solo-traveler spots, food, parks), input "Ask Docent agent any question…".
- Conversation: green user bubble right, light agent bubble left, horizontal activity cards with "+", bookmark, rating, price per booking.
- "Every change is a card you approve" (listing copy); the approval card itself was not seen. [Text] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
- Activities/tours are booked through Viator; stays are booked and paid in-app; eSIMs are sold. [Text] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)

**Behaviors reported by users/developer** [Text] — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
- "Trip" view opened on the wrong date (developer acknowledged a bug).
- Reordering stops uses "edit trip" per day; moving to another day is a separate page.
- Places offer "Open in Google Maps" with a directions icon to pick another map app (KakaoMap; Naver Map being added) — indicates a place detail view exists.
- Per-day weather is shown in planning (reviewer).
- Forced-update blocking state reported.

**Website** [Text only; layout unverified]
- Header: logo, MOBILE APP, BLOG, FAQs, plus "Start Planning" / "Get App". Footer: About us, Mobile app, Share to Save, Blog, FAQs, Terms, Privacy Policy, email, Instagram, TikTok. — [docentpro.com](https://docentpro.com/)
- Home: hero "Turn your TikTok, Instagram, YouTube & Facebook saves into a trip" + "Get the app"; "Get Inspired", "Plan in Seconds", "See it mapped & ready" sections; destination chips (San Francisco, Seoul, New York, London, Tokyo, Prague, Paris, Singapore); "Trending Collections" cards with "View collection"; testimonials; FAQ. — [docentpro.com](https://docentpro.com/)
- Mobile page: trip map, chat planning, save from social, stay booking, free-time ideas, itinerary, audio guide sections. — [mobile-app page](https://docentpro.com/mobile-app)
- Share to Save page: "Open in DocentPro" button, 3 numbered step cards, 8 source tiles, QR "Scan to install", 7-item FAQ. — [spotfetch page](https://docentpro.com/spotfetch)
- Blog: vertical article cards (cover, keyword tags, title, description, author, date). — [blog index](https://docentpro.com/blog)
- FAQs: question list. — [FAQs](https://docentpro.com/faqs)

### Inferences
- Tab mapping is likely: saved/collections map, search/discover (stays and activities), AI chat, my trips.
- "Ask AI" / sparkle buttons likely open the trip chat in the context of the current trip (consistent with the "resume trip chat from itinerary" release note).
- The headphone badge likely opens the audio player for that place.

### Gaps
- No tap-through verification of any navigation target; no loading, error, offline or empty states seen apart from the chat empty state and share "analyzing" state.
- Only one of five Shorts on the [YouTube channel](https://www.youtube.com/@DocentPro-SF/shorts) was watched (others: Lisbon, Paris, San Francisco, Kyoto creator promos).

## What is the visual style?

### Takeaway
A clean, light, map-first UI: white rounded bottom sheets, pill chips, a medium "jade" green brand accent with black text, and a geometric sans typeface. Hex values are by-eye estimates.

### Cited Findings
- Logo: white map-pin/speech bubble with two four-point sparkles on a green rounded square. — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519), [DocentPro Short](https://www.youtube.com/shorts/wdAbSkL5yBk)
- Brand green, about #48AF7E (estimated from the splash frame; also app icon). Used for selected chips, segmented control, FABs, user chat bubble, sparkle icon. — [DocentPro Short](https://www.youtube.com/shorts/wdAbSkL5yBk), [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
- 2025 screenshots: active route/pins dark forest green (about #1F6640), inactive grey; audio scrubber bright green; selected day chip black; chips light grey (about #EFF0F2). — [LangChain blog](https://www.langchain.com/blog/customers-docentpro)
- Secondary accents: orange selected pin, yellow rating star, purple hotel icon, blue-teal AI floating button. — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
- Marketing frames: black backgrounds, large white headlines. — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)
- Typeface looks like Poppins (geometric sans), bold for titles, grey for metadata; not confirmed from any stylesheet. — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519), [LangChain blog](https://www.langchain.com/blog/customers-docentpro)
- One App Store reviewer calls the UI clean, neat and intuitive. — [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519)

### Inferences
- Selected-state color seems to have changed from black (2025) to green (current listing).

### Gaps
- Exact hex codes, font files, spacing and website theme: unverified. No DocentPro dark mode was observed.

## Text wireframes (drawn by the researcher from the sources above)

### W1. Trip itinerary ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519), [LangChain blog](https://www.langchain.com/blog/customers-docentpro))
```
┌──────────────────────────────┐
│ [≡]              [↻][↗][Edit]│
│        ②──③                  │
│   ①───╱    ④     MAP         │
│                  [All Days]* │
├────────────▁▁▁▁──────────────┤
│ San Francisco   Detail view○ │
│ [Sep 20][Sep 21][Sep 22] [✦Ask AI]
│ September 20 · Saturday      │
│ ① [img🎧] Golden Gate Bridge │
│ ┊          Park/Place        │
│ ② [img🎧] Dolores Park       │
│ ③ [img ]  Restaurant         │
├──────────────────────────────┤
│  [▣]    [🔍]    [✦]    [🧳]  │
└──────────────────────────────┘
* "All Days" toggle seen in the 2025 version
```

### W2. Multi-city itinerary ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519))
```
┌──────────────────────────────┐
│ [≡]               [↗][◎][⋯] │
│  Ⓐ──Ⓑ──Ⓒ──Ⓓ──Ⓔ──Ⓕ   MAP   │
│ Routes|ⒶLondon Mar21 Mar22|Ⓑ…│
├────────────▁▁▁▁──────────────┤
│ Ⓐ London · Mar 21–22       ⋮ │
│ Day 1 · Mar 21          ⋯  ^ │
│ 🛏 Stay at <hotel>           │
│ ① [img🎧] Tower of London    │
│    ⇅ 1.9 mi            (✦)   │
│ ② [img ]  London Eye   (+)   │
└──────────────────────────────┘
```

### W3. Audio guide player ([LangChain blog](https://www.langchain.com/blog/customers-docentpro))
```
┌──────────────────────────────┐
│ ⓘ   1.0x   🗎             ✕ │
│        [ POI PHOTO ]         │
├────────────︿─────────────────┤
│ Golden Gate Bridge           │
│ Symbol of San Francisco      │
│ ━●──────────────────         │
│ 00:06                  01:11 │
│  |◀   (5)   ❚❚   (5)   ▶|    │
├──────────────────────────────┤
│ Stories                      │
│ [img] Introduction       ▷   │
│       Less than 1 minute     │
│ [img] Symbol of SF       ❚❚  │
│ [img] International Orange ▷ │
└──────────────────────────────┘
```

### W4. Collection / saved places ([DocentPro Short](https://www.youtube.com/shorts/wdAbSkL5yBk), [App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519))
```
┌──────────────────────────────┐
│ [<]               [↗][◎][⋯] │
│   ☕ ☕  (☕ selected)  MAP    │
├────────────▁▁▁▁──────────────┤
│ Tokyo cafes                  │
│ 🔒 Private · 10 items        │
│ [img] Name            🔖     │
│       ★4.4 (355) · Cafe  +   │
│       ◉ source_handle        │
│ [img] Name            🔖 +   │
│                        (+)   │
└──────────────────────────────┘
```

### W5. Stays search ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519))
```
┌──────────────────────────────┐
│  Find Your Perfect Stays     │
│ Discover  [Stays]  Activities│
│ 📍place   dates    👤1       │
│ ✦ "Close to station, walkable"
│ [⇅][⚙] (4,5★ ✕)(Breakfast)   │
│ ┌ photo           [+][🔖] ┐  │
│ │ tags: 4★ · ✦Walkable    │  │
│ │ Hotel name      $/night │  │
│ └─────────────────────────┘  │
│           (Map)              │
│  [▣]    [🔍]    [✦]    [🧳]  │
└──────────────────────────────┘
```

### W6. Trip chat ([App Store](https://apps.apple.com/us/app/docentpro-ai-trip-planner/id6474295519))
```
EMPTY                             CONVERSATION
┌───────────────────────────┐     ┌───────────────────────────┐
│ [img] Business trip to P… │     │        [Recommend things  │
│          (photo)          │     │         in Paris, 4 hrs.] │
│  Adventure awaits—        │     │ [Here are some great      │
│  ask away!                │     │  activities…]             │
│ [chip][chip]  →           │     │ [card + 🔖][card + 🔖] →  │
│ [chip][chip]  →           │     │                           │
│ [Ask Docent agent any…]   │     │ (input, not visible)      │
│ [▣]  [🔍]  [✦]  [🧳]      │     │                           │
└───────────────────────────┘     └───────────────────────────┘
```

### W7. Share-to-save ([DocentPro Short](https://www.youtube.com/shorts/wdAbSkL5yBk))
```
[social post ➤share] → [logo · 📍names… · "DocentPro is analyzing…"]
                     → [green screen "found 44 places!"] → W4
```
