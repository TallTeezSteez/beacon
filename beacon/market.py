"""The marketing notebook: what to do to get a site's business in front of people, kept beside the SEO check.

For each site it holds a business card (who it is for, what it offers, how it talks), a plan (a checklist from
the playbook that fits: an app or product sold from the site, or a local service business), the places the
business is listed, tagged links, and posts. Beacon ticks a step itself only when its own check or numbers
prove it; everything else is ticked by the owner. Nothing here is sent anywhere: Beacon does not post, email
or advertise. It plans, keeps score, and hands a helper (a person or an AI) what it needs to write.

Everything is kept in <data>/<site>/market.json, on this computer only. A site's own folder is never touched.

Where the ideas came from (no code or text taken):
  marketingskills (MIT)      one "who we are and who it is for" file that every helper reads first
  OpenSEO (MIT)              a shared memory of the business, and helpers that only state what the tool gave them
  The playbooks are our own words, written from the sources listed in the research note of Nov 12, 2026.
"""
import datetime
import urllib.parse

from . import store

KINDS = {"app": "An app or product sold from this site", "local": "A local service business"}

# what the business card asks, per kind: (key, label, hint)
CARD = {
    "app": [("name", "What it's called", "The product's name"),
            ("who", "Who it's for", "One kind of person, as exactly as you can: \"HVAC installers who size ducts by hand\""),
            ("offer", "What it does for them", "One sentence, in their words, not yours"),
            ("different", "Why this one", "What it does that the usual choice doesn't"),
            ("price", "Price", "Like: $50 once, free updates"),
            ("buy", "Where they buy it", "The address of the page with the Buy button"),
            ("proof", "Proof", "Numbers, screenshots, what a real user said"),
            ("voice", "How it talks", "Like: plain, friendly, no hype")],
    "local": [("name", "Business name", "Exactly as it is on Google"),
              ("who", "Who it's for", "Like: homeowners in Eagle Mountain and Saratoga Springs"),
              ("offer", "What you do", "The services, most wanted first"),
              ("area", "Where you work", "The towns you really go to"),
              ("phone", "Phone", "The one number used everywhere"),
              ("different", "Why you", "Like: the owner does the work; 12 years in the trade"),
              ("review_link", "Review link", "From your Google Business Profile: Ask for reviews, then copy the link"),
              ("proof", "Proof", "Review count, years, licences"),
              ("voice", "How it talks", "Like: straight, neighbourly, no pressure")],
}

# id: (group, title, why it matters, how to do it, costs money?)
PLAYBOOKS = {
    "app": {
        "card": ("Know who it's for", "Fill in the business card", "Every page, post and helper starts from it. Without it everything comes out generic.",
                 "Fill in at least who it's for and what it does for them.", False),
        "page-sound": ("A page that sells", "The site passes Beacon's check with nothing serious", "A broken or blocked page loses the visitor before they read a word.",
                       "Open the Search view and fix the red cards.", False),
        "page-opening": ("A page that sells", "Each page opens by saying what it is", "People and AI assistants both decide from the first few lines.",
                         "Fix the pages Beacon marks \"opening off topic\".", False),
        "buy-button": ("A page that sells", "The price and a Buy button are near the top", "A visitor who has to hunt for the price leaves.",
                       "Put the price, what they get, and one clear button above the first scroll.", False),
        "checkout": ("A page that sells", "A checkout takes the money and sends the download", "Until this works, nothing else here can earn anything.",
                     "Use a seller service with no monthly fee that keeps a cut of each sale and emails the buyer a download link. Buy it once yourself to see what a customer sees.", False),
        "proof": ("A page that sells", "The page shows proof", "Strangers believe pictures and other people more than claims.",
                  "Add real screenshots, a short clip, and anything a real user has said.", False),
        "phrases": ("Get found", "Each page has starting phrases", "They tell Beacon what the page is meant to be found for, so it can look up what people really type.",
                    "Press Search at the top, find \"Phrases for each page\", type one to three for each page, and press Save phrases.", False),
        "questions": ("Get found", "The pages answer what people ask", "An AI assistant quotes the page that answers the question.",
                      "Refresh numbers, then answer the questions listed under Ideas, each under a heading that asks it.", False),
        "webmaster": ("Get found", "The site is added to Google Search Console and Bing Webmaster Tools", "They are the only free way to see real searches, clicks and rankings.",
                      "Add the site at search.google.com/search-console and bing.com/webmasters.", False),
        "communities": ("Go where the people are", "Two or three places your users already talk are picked", "A small room full of the right people beats a big launch to strangers.",
                        "Find the forums, groups and subreddits for the trade or hobby. Answer questions there first; mention the app when it truly fits.", False),
        "listed": ("Go where the people are", "The app is live on at least three listing sites", "Each gives a little steady traffic and a link back.",
                   "Work down Places below; mark each one when it is live.", False),
        "tagged": ("Go where the people are", "Links you post are tagged", "Without a tag you can't tell which post or listing sent anyone.",
                   "Make the link under Tagged links before you post it anywhere.", False),
        "rhythm": ("Go where the people are", "Something useful goes out at least every two weeks", "Showing up again and again is what works; one big push fades in days.",
                   "Write a post from an idea below, post it, and mark it posted.", False),
        "emails": ("Stay in touch", "Buyers and interested visitors can leave an email", "The people who already care are the cheapest to reach again.",
                   "Add one box (\"tell me about updates\") tied to a free email plan.", False),
        "updates": ("Stay in touch", "Each new version is announced", "A new version is the easiest honest reason to post and to email.",
                    "When you ship, write what changed in two lines and send it everywhere on the plan.", False),
        "counting": ("Count what worked", "Visits to the site are being counted", "You can't do more of what works without knowing what it was.",
                     "Turn on your host's visit counting, or add a simple counter.", False),
        "monthly": ("Count what worked", "Once a month, the tagged links are looked at", "Most efforts do nothing; one or two do most of it.",
                    "See which links brought visits and sales. Do more of those; drop the rest.", False),
    },
    "local": {
        "card": ("Know who it's for", "Fill in the business card", "Every page, post, review reply and helper starts from it.",
                 "Fill in at least the name, what you do, where, and the phone.", False),
        "gbp-claim": ("Be on the map", "The Google Business Profile is claimed", "It is what shows in the map results when someone searches \"furnace repair near me\". It is free.",
                      "Go to business.google.com, sign in, search the business name, claim it and verify.", False),
        "gbp-fill": ("Be on the map", "The profile is filled in completely", "Google shows complete, active profiles first.",
                     "Main category HVAC contractor, the towns you serve (hide a home address), hours, phone, every service, real photos of your work.", False),
        "same-details": ("Be on the map", "The name, address and phone are the same everywhere", "Mismatched details make search engines unsure it is one business.",
                         "Copy them letter for letter from the business card to every listing and to the site.", False),
        "listed": ("Be on the map", "The business is live on at least three other listings", "Maps and assistants check more than Google.",
                   "Work down Places below; mark each one when it is live.", False),
        "review-link": ("Reviews", "The review link is saved", "Asking is only easy when the link is one tap away.",
                        "In the Google profile choose Ask for reviews, copy the link, and paste it into the business card.", False),
        "review-ask": ("Reviews", "Every happy customer is asked the day the job is done", "Reviews are what people read before they call, and a steady trickle beats a burst.",
                       "Send the message under Review message while you are still in the driveway.", False),
        "review-reply": ("Reviews", "Every review gets a reply", "A reply shows the next reader that someone is home.",
                         "Thank the good ones by name. Answer a bad one calmly, once, with a way to reach you.", False),
        "site": ("A site that gets the call", "The business has a website Beacon can read", "The profile sends people to it, and assistants read it to decide who to name.",
                 "A few plain pages are enough: what you do, where, the phone, proof.", False),
        "site-entry": ("A site that gets the call", "The site's search data says who you are, where, and when you're open",
                       "It is how search engines and assistants read your name, phone, area and hours without guessing.",
                       "Add a LocalBusiness entry to the home page (HVACBusiness for heating and air) with the same details as the business card. "
                       "A helper can write it; Beacon's check then says if anything is missing.", False),
        "page-sound": ("A site that gets the call", "The site passes Beacon's check with nothing serious", "A broken or blocked page loses the caller.",
                       "Open the Search view and fix the red cards.", False),
        "call-button": ("A site that gets the call", "The phone number is at the top of every page and dials when tapped", "Most people are on a phone with a broken furnace.",
                        "Put the number in the header as a tap-to-call link.", False),
        "service-pages": ("A site that gets the call", "Each main service has its own page", "People search for the job (\"furnace tune-up\"), not for \"HVAC\".",
                          "One page each for the services you want most, saying what it is, what it costs or how it's priced, and where you do it.", False),
        "answer-fast": ("Answer fast", "Calls are answered, or returned within minutes", "The first company to pick up usually gets the job, and Google watches missed calls on its ads.",
                        "Decide who answers while you are on a job, even if it is a text-back.", False),
        "past-customers": ("Stay in touch", "Past customers are kept on a list", "Someone you already helped is the easiest next job.",
                           "Name, phone or email, what you did and when. A spreadsheet is fine.", False),
        "seasonal": ("Stay in touch", "Past customers hear from you before each season", "A tune-up reminder in September fills the slow weeks.",
                     "Twice a year: a short, useful note and a way to book.", False),
        "rhythm": ("Stay in touch", "Something goes on the Google profile at least every two weeks", "An active profile ranks above a quiet one.",
                   "A photo of a finished job with two lines about it is enough. Mark it posted below.", False),
        "ask-how": ("Count what worked", "Every caller is asked how they found you", "It is the only way to know what to do more of.",
                    "Ask, and write it down with the job.", False),
        "paid-leads": ("When you're ready to spend", "Google Local Services Ads are tried", "They sit above everything else and you pay per lead, not per click. Lean on reviews first; they decide how often you are shown.",
                       "Only after the profile and reviews are in shape. Set a small weekly budget and answer every call.", True),
    },
}

# places to be listed, per kind: (name, what it is)
PLACES = {
    "app": [("Product Hunt", "Launch site. Works best when you already have people to send"),
            ("Hacker News (Show HN)", "For things builders find interesting. One honest post"),
            ("Indie Hackers", "A community of people building small products"),
            ("BetaList", "Listing for new products"),
            ("Microlaunch", "A smaller, friendlier launch site"),
            ("AlternativeTo", "People looking for an alternative to a known app")],
    "local": [("Google Business Profile", "The one that matters most"),
              ("Bing Places", "Bing's map, and the assistants that lean on Bing"),
              ("Apple Business Connect", "Apple Maps and Siri"),
              ("Facebook Page", "Where neighbours recommend people"),
              ("Yelp", "Other map apps and assistants read it"),
              ("Nextdoor", "Neighbourhood recommendations")],
}
STATUSES = ("not yet", "sent in", "live")
MEDIUMS = {"post": "social", "listing": "referral", "email": "email", "ad": "paid", "other": "other"}
POST_STATUSES = ("draft", "ready", "posted")


def _file(key):
    return store.DATA / key / "market.json"


def load(key):
    saved = store._read(_file(key), {})
    return {"kind": saved.get("kind", ""), "card": saved.get("card", {}), "ticks": saved.get("ticks", {}),
            "places": saved.get("places", {}), "links": saved.get("links", []), "posts": saved.get("posts", []), "next_id": saved.get("next_id", 1)}


def _clip(value, most=600):
    return " ".join(str(value or "").split())[:most]


def tag_link(address, where, medium, what=""):
    """The address with the tags that tell a visit counter where the visitor came from. Tags already on it are replaced."""
    address = address.strip()
    if not address.lower().startswith(("http://", "https://")):
        address = "https://" + address
    parts = urllib.parse.urlsplit(address)
    slug = lambda s: "-".join("".join(c if c.isalnum() else " " for c in s.lower()).split())
    kept = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if not k.startswith("utm_")]
    tags = [("utm_source", slug(where)), ("utm_medium", MEDIUMS.get(medium, "other"))] + ([("utm_campaign", slug(what))] if slug(what) else [])
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path or "/", urllib.parse.urlencode(kept + tags), parts.fragment))


def apply(key, change):
    """Makes one change to a site's notebook and saves it. Returns a sentence saying what happened.
    Raises ValueError with a plain sentence when the change makes no sense."""
    m = load(key)
    do = change.get("do")
    today = datetime.date.today().isoformat()
    if do == "kind":
        if change.get("kind") not in KINDS:
            raise ValueError("Pick one: an app or product, or a local service business.")
        m["kind"], said = change["kind"], "Saved."
    elif not m["kind"]:
        raise ValueError("First say what kind of business this is.")
    elif do == "card":
        allowed = {k for k, _, _ in CARD[m["kind"]]}
        m["card"] = {k: _clip(v) for k, v in (change.get("card") or {}).items() if k in allowed and _clip(v)}
        said = "Business card saved."
    elif do == "tick":
        if change.get("id") not in PLAYBOOKS[m["kind"]]:
            raise ValueError("That step is not on this plan.")
        if change.get("done"):
            m["ticks"][change["id"]] = today
        else:
            m["ticks"].pop(change["id"], None)
        said = "Saved."
    elif do == "place":
        name = _clip(change.get("name"), 80)
        if not name or change.get("status") not in STATUSES:
            raise ValueError("Name the place and say where it stands.")
        m["places"][name] = {"status": change["status"], "link": _clip(change.get("link"), 300), "day": today}
        said = "Saved."
    elif do == "link":
        if not _clip(change.get("page")) or not _clip(change.get("where")):
            raise ValueError("Give the page's address and where you are posting it.")
        url = tag_link(_clip(change["page"], 300), _clip(change["where"], 60), change.get("medium", "post"), _clip(change.get("what"), 60))
        m["links"].insert(0, {"id": m["next_id"], "url": url, "where": _clip(change["where"], 60), "what": _clip(change.get("what"), 60), "day": today})
        m["next_id"] += 1
        said = url
    elif do == "post":
        text = str(change.get("text") or "").strip()[:4000]
        if not text:
            raise ValueError("Write the post first.")
        m["posts"].insert(0, {"id": m["next_id"], "text": text, "where": _clip(change.get("where"), 60), "status": "draft", "day": today})
        m["next_id"] += 1
        said = "Post saved as a draft."
    elif do == "post-status":
        post = next((p for p in m["posts"] if p["id"] == change.get("id")), None)
        if post is None or change.get("status") not in POST_STATUSES:
            raise ValueError("That post is not in the notebook.")
        post["status"], post["day"] = change["status"], today
        said = "Saved."
    elif do == "remove":
        kind = "posts" if change.get("what") == "post" else "links" if change.get("what") == "link" else None
        if kind is None:
            raise ValueError("Remove what?")
        m[kind] = [x for x in m[kind] if x["id"] != change.get("id")]
        said = "Removed."
    else:
        raise ValueError("Beacon doesn't know that change.")
    store._write(_file(key), m)
    return said


# "Show more" on a step's card: what it is, how to do it step by step, and how you know it is done.
SAME = {
    "card": ["What it is: a short description of the business that every post, page and helper starts from.",
             "Where: the Business card section, just below on this page.",
             "Tip: \"Who it's for\" matters most. Name one kind of person, not \"everyone\".",
             "Done when: Beacon ticks it once \"Who it's for\" and the line after it are filled in and saved."],
    "page-sound": ["What it is: Beacon's check found problems it marks critical (red). Those can stop a page being found or opened.",
                   "Step by step: press Search at the top. The red cards come first. Each one says what is wrong and how to fix it.",
                   "Rather not fix it yourself? Ask the fixer helper. It works in a copy of the site and asks before anything is applied.",
                   "Done when: Beacon ticks it once Check now finds nothing critical."],
    "listed": ["What it is: other sites that list businesses like yours, where people go looking.",
               "Where: the Places section below. Each line has a box for where it stands and a box for its address once it is live.",
               "Done when: Beacon ticks it once three places are marked live."],
}
MORE = {
    "app": {
        "page-opening": ["What it is: the first lines under each page's main heading. Search engines and AI assistants lift most of their quotes from there.",
                         "A good opening: one or two plain sentences that use the heading's own words and say what the thing is and who it's for.",
                         "Step by step: press the \"to fix\" link on this card to see which pages. Rewrite the first paragraph of each. Press Check now.",
                         "Done when: Beacon ticks it once no page is marked \"opening off topic\" or \"answer not first\"."],
        "buy-button": ["What it is: a visitor should see what it costs and how to get it without scrolling.",
                       "Put there: the price, one line on what they get (the download, updates), and one button.",
                       "Check it: open the page on your phone. Can you see the price and the button before you scroll?",
                       "Done when: you tick it. Beacon can't see this one."],
        "checkout": ["What it is: a service that takes the card payment and emails the buyer the download link, so you never handle card numbers.",
                     "Step by step: make an account with the service you pick, add the app as a digital product at your price, upload the download file, "
                     "copy the product's link, and put that link on the Buy button.",
                     "Fees change, so read the service's own pricing page before you pick.",
                     "Done when: you have bought it once yourself and got the download, and you tick it."],
        "proof": ["What it is: anything that shows the app is real and works.",
                  "Good proof: real screenshots, a short screen recording, a before and after, a sentence from a real user who said you may use it.",
                  "Never: made-up reviews or numbers.",
                  "Done when: you tick it."],
        "phrases": ["What it is: a starting phrase is what someone would type into a search box to find this page, like \"duct size calculator\".",
                    "Why Beacon needs it: it looks up what people really type and ask around those phrases, and checks the page uses the words.",
                    "Step by step: press Search at the top and scroll to \"Phrases for each page\". Type one to three phrases for each page, "
                    "with commas between them. Press Save phrases, then Refresh numbers.",
                    "Keep it plain: phrases are sent to search engines, so never put a name, an email or anything private in one.",
                    "Done when: Beacon ticks it once at least one page has a starting phrase. The card lists the pages that still have none."],
        "questions": ["What it is: real questions people type into search engines around your starting phrases.",
                      "Step by step: press Refresh numbers in the Search view. Come back and look under Ideas. For each question, add a heading "
                      "on the page named beside it that asks the question, and answer it in the first sentence under that heading.",
                      "Done when: Beacon ticks it once every question seen on two or more search engines has a heading that asks it."],
        "webmaster": ["What it is: two free tools, one from Google and one from Microsoft, that show what people searched to find you and which pages are listed.",
                      "Needs: the site live on its own address, and a sign-in with each.",
                      "Step by step: go to search.google.com/search-console, add the site, and prove it is yours the way it asks. Then the same at bing.com/webmasters.",
                      "Later: download a report from each and Beacon can read it (`beacon import`).",
                      "Done when: you tick it."],
        "communities": ["What it is: the places online where the people on your business card already ask each other questions.",
                        "How to pick: search the trade or hobby with \"forum\", \"subreddit\" or \"Facebook group\". Pick two or three you would read anyway.",
                        "The rule: be useful first. Read each place's rules about promoting your own work before you post a link.",
                        "Done when: you tick it."],
        "tagged": ["What it is: a tagged link is your normal link with a short label on the end that says where you posted it.",
                   "Why: a visit counter can then tell \"came from Reddit\" from \"came from the newsletter\".",
                   "Step by step: go to Tagged links below, paste your page's address, say where it is going, and post the link it gives you.",
                   "Done when: Beacon ticks it after the first link is made."],
        "rhythm": ["What it is: a steady habit beats a burst. One useful thing every two weeks.",
                   "Ideas: answer one question from Ideas below, show one thing the app does, or say what changed in the last version.",
                   "Step by step: write it under Posts below (or have the marketer helper draft it), post it yourself, then mark it posted.",
                   "Done when: Beacon ticks it while a post is marked posted in the last 14 days."],
        "emails": ["What it is: one box where a visitor leaves an email to hear about updates. These are the people most likely to buy.",
                   "Needs: a free plan with an email service.",
                   "The rule: only email people who asked, and every email needs a way to unsubscribe. The service handles that part.",
                   "Done when: you tick it."],
        "updates": ["What it is: every new version is a reason to show up again.",
                    "What to write: two lines. What is new, and who it helps.",
                    "Where: your email list, the places you picked, and the listing sites that show updates.",
                    "Done when: you tick it."],
        "counting": ["What it is: a count of how many people visit the site and where they came from.",
                     "Needs: your host's own visit counting if it has one, or a small counter added to the site.",
                     "Why: without it you can't tell which marketing worked.",
                     "Done when: you tick it."],
        "monthly": ["What it is: ten minutes, once a month.",
                    "Step by step: open your visit counter and look at where visits came from. The tagged links show up by name. Note which ones brought sales.",
                    "Then: do more of what worked and stop what didn't.",
                    "Done when: you tick it. Untick it at the start of each month."],
    },
    "local": {
        "gbp-claim": ["What it is: the free Google listing that puts the business on Google Maps and in the map box in search.",
                      "Step by step: go to business.google.com and sign in with the Google account that should own it. Type the business name. "
                      "If it is already there, claim it. If not, add it. Then follow what Google asks to verify you.",
                      "Done when: the profile says it is verified, and you tick it."],
        "gbp-fill": ["What it is: every blank on the profile filled in.",
                     "Checklist: main category, the towns you serve, hours, phone, website, each service by name, and real photos of finished jobs.",
                     "Working from home? Hide the address and list the towns you serve instead.",
                     "Done when: you tick it."],
        "same-details": ["What it is: the business name, the address or towns, and the phone, spelled the same on every site.",
                         "Why: a different phone number, or \"Heating & Air\" on one site and \"Heating and Air\" on another, can look like two businesses.",
                         "Step by step: fill in the business card here first. Then copy from it every time you fill in a listing.",
                         "Done when: you tick it."],
        "review-link": ["What it is: a short link that opens the \"write a review\" box for your business.",
                        "Step by step: open your Google Business Profile, choose Ask for reviews, copy the link, paste it into Review link on the business card below, and save.",
                        "What you get: Beacon then writes a review message you can copy and text.",
                        "Done when: Beacon ticks it once the link is saved."],
        "review-ask": ["What it is: asking every happy customer, the same day.",
                       "Step by step: copy the Review message on this page (it shows once the review link is saved) and text it before you leave.",
                       "Never: offer a discount or a gift for a review, or ask only the people you expect five stars from. Google's rules forbid both.",
                       "Done when: you tick it."],
        "review-reply": ["What it is: a short reply under every review, good or bad.",
                         "Good ones: thank them by name and mention the job.",
                         "Bad ones: stay calm, answer once, and give a way to reach you. The next reader is who you are writing for.",
                         "Done when: you tick it."],
        "site": ["What it is: a small website for the business. Beacon needs one to check.",
                 "Enough to start: one page with what you do, the towns, the phone as a link that dials, and a few photos.",
                 "Then: add it to Beacon with Add a site in the Search view, by its folder or its address.",
                 "Done when: Beacon ticks it after the site's first check."],
        "site-entry": ["What it is: a small block on the home page, written for search engines and not shown to visitors, that states the business name, phone, area and hours.",
                       "You don't write it by hand: ask the fixer helper to add it from the business card.",
                       "Done when: Beacon ticks it once its check finds the entry with nothing missing."],
        "call-button": ["What it is: the phone number at the top of every page, as a link that dials when tapped on a phone.",
                        "Check it: open the site on your phone and tap the number.",
                        "Done when: you tick it."],
        "service-pages": ["What it is: one page for each job you want more of, like \"Furnace tune-up\" or \"AC install\".",
                          "Each page says: what the job is, what it costs or how it is priced, which towns, and how to book.",
                          "Done when: you tick it."],
        "answer-fast": ["What it is: a plan for the phone while you are on a job.",
                        "Choices: a person who answers, a voicemail that says when you will call back, or an automatic text back for a missed call.",
                        "Done when: you tick it."],
        "past-customers": ["What it is: a simple list of everyone you have done work for.",
                           "Columns: name, phone or email, town, what you did, and the date.",
                           "Keep it private: it is customer details, so it stays out of Beacon and out of chats.",
                           "Done when: you tick it."],
        "seasonal": ["What it is: a short note to past customers before heating season and before cooling season.",
                     "What to say: one useful tip, and how to book a tune-up.",
                     "Done when: you tick it. Untick it each season."],
        "rhythm": ["What it is: a small update on the Google profile every two weeks.",
                   "Step by step: take a photo of a finished job. In the Google profile, add an update with the photo and two lines about it. "
                   "Then add it under Posts below and mark it posted.",
                   "Done when: Beacon ticks it while a post is marked posted in the last 14 days."],
        "ask-how": ["What it is: one question on every call: \"How did you find us?\"",
                    "Why: it is the simplest way to learn which listing or review brought the job.",
                    "Step by step: write the answer down with the job, in the same list as your past customers.",
                    "Done when: you tick it."],
        "paid-leads": ["What it is: Google's ads for local services. You pay for each lead it sends.",
                       "Costs money: leave it until the free steps are done.",
                       "Done when: you tick it."],
    },
}


def more(kind, step):
    """The longer explanation for a step, as a list of short lines."""
    return MORE.get(kind, {}).get(step) or SAME.get(step) or []


def _grouped(check, site, pick):
    """The check's problems that hold a step back, grouped by kind: what each means, how to fix it, and the pages it is on."""
    from .audit import RULES
    label = site.label if site else (lambda page: page)
    groups = {}
    for i in (check or {}).get("issues", []):
        if pick(i):
            rule = RULES.get(i["kind"], ("", i["kind"], ""))
            group = groups.setdefault(i["kind"], {"means": rule[1], "fix": rule[2], "pages": []})
            group["pages"].append({"page": label(i["page"]), "detail": i.get("detail", "")})
    return list(groups.values())


def _proved(step, m, site, check, numbers):
    """(done?, detail) for the steps Beacon can prove from its own check and numbers, or None when it can't say.
    A step it cannot prove is left for the owner to tick. A third part, when there is one, lists what holds the
    step back: groups of {means, fix, pages}."""
    kinds = {i["kind"] for i in check["issues"]} if check else set()
    recent = (datetime.date.today() - datetime.timedelta(days=14)).isoformat()
    if step == "card":
        names = {key: label for key, label, _ in CARD.get(m["kind"], [])}
        lacking = [names.get(key, key) for key in ("who", "offer") if not m["card"].get(key)]
        return not lacking, "still needs: " + ", ".join(lacking) if lacking else ""
    if step == "site":
        return bool(check and check.get("pages")), "" if check else "no check yet"
    if step == "site-entry":
        if not check or "schema_types" not in check:
            return None  # an older check did not keep the kinds of search data it saw
        from .extra import LOCAL_BUSINESS
        if not set(check["schema_types"]) & LOCAL_BUSINESS:
            return False, "no business entry on the site yet"
        return ("schema-local-business" not in kinds, "the entry is missing parts" if "schema-local-business" in kinds else "",
                _grouped(check, site, lambda i: i["kind"] == "schema-local-business"))
    if step == "page-sound":
        if not check:
            return None
        n = check["counts"]["critical"]
        return n == 0, f"{n} serious to fix" if n else "", _grouped(check, site, lambda i: i.get("severity") == "critical")
    if step == "page-opening":
        if not check:
            return None
        held = _grouped(check, site, lambda i: i["kind"] in ("opening-off-topic", "answer-not-first"))
        off = len({p["page"] for g in held for p in g["pages"]})
        return off == 0, f"{off} page{'' if off == 1 else 's'} to fix" if off else "", held
    if step == "phrases":
        if not site:
            return False, ""
        pages = sorted({site.page_name(f) for f in site.page_files()} - site.skip)
        without = [p for p in pages if not site.seeds.get(p)]
        held = [{"means": "These pages have no starting phrase yet, so Beacon can't look up what people type to find them.",
                 "fix": "In the Search view, under Phrases for each page, give each one to three. A page nobody should search for can stay empty.",
                 "pages": [{"page": site.label(p), "detail": ""} for p in without]}] if without else []
        return len(without) < len(pages), f"{len(without)} page{'' if len(without) == 1 else 's'} without one" if without else "", held
    if step == "questions":
        asked = [q for q in (numbers or {}).get("questions", []) if q["engines"] >= 2]
        if not asked:
            return None
        label = site.label if site else (lambda page: page)
        waiting = [{"page": label(q["page"]), "detail": q["question"]} for q in asked if q["heading"] != "yes"]
        held = [{"means": "People ask these on two or more search engines, and no heading on the page asks them yet.",
                 "fix": "Add a heading that asks each question, and answer it in the first sentence under the heading.", "pages": waiting}] if waiting else []
        return not waiting, f"{len(waiting)} of {len(asked)} still open" if waiting else "", held
    if step == "listed":
        live = sum(1 for name, p in m["places"].items() if p["status"] == "live" and name != "Google Business Profile")
        return live >= 3, f"{live} live"
    if step == "tagged":
        return bool(m["links"]), ""
    if step == "rhythm":
        return any(p["status"] == "posted" and p["day"] >= recent for p in m["posts"]), ""
    if step == "review-link":
        return bool(m["card"].get("review_link")), ""
    return None


def state(key, site=None, check=None, numbers=None):
    """Everything the dashboard and a helper need for one site's marketing: the card, the plan with what is
    done, the places, the links, the posts, and ideas drawn from Beacon's own numbers."""
    m = load(key)
    out = {"kind": m["kind"], "kinds": KINDS, "card": m["card"], "fields": [], "plan": [], "places": [], "links": m["links"][:50],
           "posts": m["posts"][:50], "ideas": [], "review_ask": "", "done": 0, "steps": 0}
    if not m["kind"]:
        return out
    out["fields"] = [{"key": k, "label": label, "hint": hint} for k, label, hint in CARD[m["kind"]]]
    for step, (group, title, why, how, costs) in PLAYBOOKS[m["kind"]].items():
        proved = _proved(step, m, site, check, numbers)
        done = proved[0] if proved is not None else step in m["ticks"]
        out["plan"].append({"id": step, "group": group, "title": title, "why": why, "how": how, "costs": costs, "done": bool(done),
                            "by_beacon": proved is not None, "detail": proved[1] if proved is not None else "",
                            "items": proved[2] if proved is not None and len(proved) > 2 else [], "more": more(m["kind"], step)})
    free = [s for s in out["plan"] if not s["costs"]]
    out["done"], out["steps"] = sum(1 for s in free if s["done"]), len(free)
    names = [n for n, _ in PLACES[m["kind"]]] + [n for n in m["places"] if n not in dict(PLACES[m["kind"]])]
    about = dict(PLACES[m["kind"]])
    out["places"] = [{"name": n, "about": about.get(n, ""), **{"status": "not yet", "link": "", "day": ""}, **m["places"].get(n, {})} for n in names]
    # ideas: only what Beacon's own numbers show people asking, never made up
    label = site.label if site else (lambda p: p)
    asked = sorted((q for q in (numbers or {}).get("questions", []) if q["heading"] != "yes"), key=lambda q: (-q["engines"], q["question"]))
    out["ideas"] = [{"text": f"Answer \"{q['question']}\"", "page": label(q["page"]), "seen": q["engines"]} for q in asked[:12]]
    if m["kind"] == "local" and m["card"].get("review_link"):
        name = m["card"].get("name") or "us"
        out["review_ask"] = (f"Thanks for having {name} out today. If you were happy with the work, a quick Google review helps a small "
                             f"business like ours more than anything: {m['card']['review_link']}")
    return out


def brief(key, site=None, check=None, numbers=None, say=print):
    """The notebook as plain text, for a person in a hurry or a helper that can't open the dashboard."""
    s = state(key, site, check, numbers)
    if not s["kind"]:
        say("Marketing: not started. Open the dashboard's Marketing view and say what kind of business this is.")
        return 0
    say(f"Marketing notebook ({KINDS[s['kind']].lower()}): {s['done']} of {s['steps']} free steps done")
    say("Business card:")
    for f in s["fields"]:
        say(f"  {f['label']}: {s['card'].get(f['key'], '(not filled in)')}")
    group = None
    for step in s["plan"]:
        if step["group"] != group:
            group = step["group"]
            say(f"{group}:")
        mark = "done" if step["done"] else "to do"
        say(f"  [{mark:5}] {step['title']}" + (f" ({step['detail']})" if step["detail"] else "") + (" [costs money]" if step["costs"] else ""))
        if not step["done"]:
            say(f"          why: {step['why']}")
            say(f"          how: {step['how']}")
    live = [p["name"] for p in s["places"] if p["status"] == "live"]
    say("Listed on: " + (", ".join(live) or "nowhere yet"))
    if s["ideas"]:
        say("Ideas from what people ask (write a post or a section for each):")
        for i in s["ideas"]:
            say(f"  [{i['seen']}/3] {i['page']}: {i['text']}")
    drafts = [p for p in s["posts"] if p["status"] != "posted"]
    say(f"Posts waiting: {len(drafts)}")
    return 0
