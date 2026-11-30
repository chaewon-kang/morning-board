# Journal

## 2026-11-27

The folder held a brief, a list of questions and a design, and nothing that could run. No tests, no repository, no way to tell a good change from a bad one.

I made the repository first, and wrote the ignore list before staging anything, since the repository will be public and personal files are kept out of it. Then I wrote the privacy test before anything it guards: it looks at what git tracks, not at what is on disk, and fails on a document, a file under `private/`, or an e-mail address outside a short list. The first run failed honestly: my own test file held a sample address. I now build it in pieces so the file carries none.

One more observation: the harness calls pytest as a module (`uv run python -m pytest`), a form that works on every platform, the runners included.

The harness runs the Python tests and the Node tests one after the other and runs both even when the first fails, so one failure never hides another. Personal notes now sit in an ignored folder, and the tracked files say "the user".

## 2026-11-27, later

Laid the first specimens on the bench: the record types, two small text helpers, the loader for field files and the five fields themselves. An item now refuses to exist with a region, kind or remote value the board does not know, and refuses a date with no time zone; better a loud failure at the door than a quiet wrong answer in the page.

Two things worth noting. The HTML parser I had listed refuses its old engine and asks for the newer one, a one-line change. And a stem such as "neuro" will not match "Neuroscience" once matching is by whole words, so the fields write stems as regular expressions and keep plain words for everything else. I checked the five fields by hand against the titles they must catch and the ones they must pass over; the real matcher comes later and will repeat that check.

The reviewer caught a thing I had talked myself into: one hiring API sends its posting HTML escaped, so the tags arrive as text and my parser dutifully kept them. The cleaner now looks again, once, when markup or entities are left after the first pass, and a lone "<" or "&" in honest prose is left alone. Weights must now name all three kinds, and a date counts as zoned only if it can report an offset.

## 2026-11-27, evening

Taught the board to read a place, a work arrangement, a visa sentence and a pay line, with the vocabulary kept in two plain YAML files rather than in code. The rule I held to is the one the project began with: a label is given only on explicit wording, and "unknown" is a fine answer.

Notes from the bench. A state or province beats a bare city, which is how "London, ON" lands in Canada and "London, UK" in Britain; names that live in several countries ("Cambridge", "Georgia") stay unknown unless the employer's own country settles it. Two-letter codes are read only after a comma, dash or "Remote" and only when they end the place, so the word "on" in "on site" is never Ontario. "Yes" for sponsorship needs a sentence that says it with no "not", "unless" or "only" nearby; a posting that both offers and denies is left unknown. TN counts as a visa only beside visa wording (Tennessee is a state), and OPT only in capitals. One trap in the config itself: YAML reads a bare ON as true, so the Ontario code is quoted.

## 2026-11-27, night

Wrote the part that weighs a posting against a field. A title hit is worth three points, a hit only in the description one, each pattern counted once; any excluded word in the title drops the posting, and every group of required words needs a hit somewhere in the text. The points are then scaled by the field's weight for the kind, halved every fourteen days (an undated posting is treated as half fresh, a date in the future as today), cut to a quarter when a job abroad says it will not sponsor, nudged up a tenth for the United States and down by fifteen percent when it came from a board rather than the employer. Nothing is rounded, since the page shows the number as it is.

Notes from the bench. A plain word is matched whole, so "PM" leaves "rpm" alone, while Korean words match as substrings because Korean has no spaces to stand on. A broken regular expression now says which pattern it was instead of dying with a bare parser error. The five fields passed the eleven seed titles as they stood, so I left them untouched.

## 2026-11-27, late night

Built the one door every source must pass through. It asks with a plain GET, only over http or https, and says who it is with a generic name and nothing more. It leaves two seconds between visits to the same host, keeps what it was given for a day, and answers a repeat question from the shelf without knocking again. A server error, a "too many requests" or a dropped connection earns up to two more tries; a "no" (401, 403, 404 and the rest of that family) is taken as a no. If a server asks for more than a minute's patience, the board gives up for the day rather than sit and wait.

Notes from the bench. Every error names its address with passwords and key-like query values masked, and the cache files are named by a hash, so a secret never reaches a log, a message or a filename. The small protocol beside it judges each employer: items mean "ok", none means "empty", a refusal or a reshaped answer means "failed" with a short reason, and any other surprise is also "failed", so one broken adapter cannot stop the morning run. The registry of adapters skips only an adapter that does not exist yet; a broken one is allowed to shout.

## 2026-11-27, small hours

Wrote the first reader for a real hiring page: Greenhouse's public board list. One polite request to a research institute's board gave twenty-one postings; I kept five as the specimen. Each becomes a plain record with its title, link, place, date, department and office labels, and a description stripped of markup. It does not judge anything; place, pay and visas are left for the stages that follow.

Notes from the bench. The description arrives with its tags escaped, so it had to be unescaped before it could be stripped. The date is the first publication, or the last update when that is missing, always set to UTC. A posting without an id, title or link is passed over, but if every posting on a non-empty board must be passed over, the reader raises its hand and says the shape has changed, so a reshaped answer can never pass for a healthy board. A board with no postings at all is simply empty.

## 2026-11-27, first light

Opened the employer directory with its first batch: 78 entries. Twenty-four are fetchable, every one a Greenhouse board whose own name matched the employer and which the board's own reader found alive (581 postings that day). Fifty-four are link-only: 25 Ashby and Lever boards waiting for their readers, and 29 careers pages. Six candidates were turned away. By field the fetchable entries are medical AI 21, health product 17, UX design 11, academic neuroscience 5 and neurotech 5; the scientific side is thin, since nearly every institute and university hires through something other than Greenhouse.

Notes from the bench. Twenty-one careers pages could not be confirmed because the connection failed. None of them could be reached from the first development network, so their entries say only that the connection failed. I did not switch the checks off, and no entry claims a 200 it did not get. Institutes and universities stay on the list on that footing; hospital groups and companies that could not be confirmed were dropped. The visa label `h1b_lottery_exempt` is on only for US universities and clearly nonprofit institutes (Biohub waits until the employing entity is confirmed), and the official visa findings, with what remains unconfirmed, are written down in SOURCES.md.

## 2026-11-27, dawn

Joined the parts into one daily round and ran it on the real directory. Each fetchable employer is asked once through the polite door, its postings are labelled and scored, and the two files the page reads are written to a scratch folder beside the target, checked there, and only then moved into place, `jobs.json` first and `meta.json` last. If the check fails the old board stays exactly as it was. A failed employer keeps yesterday's postings marked stale; one that truly lists nothing loses them; an empty or malformed result never replaces a good one.

Notes from the bench. First real run, 49 seconds: 24 employers ok, none empty, none failed (the 54 link-only ones are listed and never asked). 581 postings fetched, 178 matched. By field: medical AI 76, neurotech 75, health product planning 26, UX design 12, academic neuroscience 4 (one posting can match two fields, so these add to more than 178). By place: US 168, other countries 6, Canada 1, Britain 1, undecided 2. By field and place: medical AI is 71 US, 4 elsewhere, 1 Canada; neurotech 74 US, 1 elsewhere; health product 24 US, 2 undecided or elsewhere; UX design 9 US, 2 undecided, 1 Britain; academic neuroscience all 4 in the US. The second run came from the shelf in 4 seconds, with the same 178 postings, the same ids, no duplicates. Only seven scores moved, by 0.001, because age is measured from the minute of the run: honest decay, not drift. The board is thin outside the US and Korea has none yet, which the next sources must answer.

## 2026-11-27, morning edition

Set the board in type. The page is one file of structure, one of style, and two of script: `logic.js` decides what becomes a card and what each badge may say, with no hands on the page, and `app.js` only fetches, prints and listens. The judgement was written test first against the sample board; the tests failed against an empty module before a line of it existed.

Notes from the bench. A role stated as unpaid never reaches the page. A Korean posting carries no visa badge, since sponsorship does not apply at home. A place the board could not settle shows only while all five places are on; a place outside the five waits behind "N hidden outside your places · show", and the same line offers to hide them again. The US-and-Canada postings the classifier left as UNKNOWN are shown by their two countries, not as unknown. A disabled source shows no check time, because it was never asked. A strict content policy keeps out inline script, inline style and every other host, so no font, counter or library is fetched.

On the real board (178 postings): 172 cards with every field and place, 6 hidden outside the places, ten on first view and 162 behind "Show more". With the US alone 170, Canada 3, Britain 1, Korea 0, the Remote chip 0. "Remote only" keeps 48, "hide no sponsorship" 150, "direct only" all 172 (every posting today is direct). By field: neurotech 74, medical AI 72, health product planning 25, UX design 12, academic neuroscience 4. Every link is http(s). The page was served locally and each file answered 200; it has not yet been looked at in a real browser, at phone width or in the dark theme, and three cards are still to be checked against their source postings.

## 2026-11-27, afternoon

Wrote the two workflows that will keep the board without any laptop. One runs the tests on every push. The other wakes at 21:00 UTC, which is six in the morning in Korea, fetches the day's postings and hands only `public/` to Pages. They are checked here as data: triggers, permissions, the order of the steps, and that nothing but `public` is ever uploaded.

Notes from the bench. Before fetching, the daily run asks the live page for yesterday's two files and shrugs if there are none, so the first run starts clean. If the fetch or its check fails, the run stops before the upload and the old page stays. GitHub switches off scheduled runs in a quiet public repository after 60 days; I noted it and built nothing against it. None of this has touched GitHub yet: the first upload waits on the owner to make the repository, say what may be public and turn on Pages.

## 2026-11-30

On the real page, a posting from a hiring page in Oulu, Finland, was tagged as a United States job. The place classifier did not know "Oulu", and when it knew nothing it borrowed the employer's country, which is a region on a guess.

The employer's region may now stand in only when the location is empty or made of nothing but generic words ("Remote", "Hybrid", "Multiple locations", "TBD"), or to settle an ambiguous name such as "Georgia" or "London", and then only if that country is one the name can really mean. Any other place the vocabulary does not know is left unknown, whatever the employer says. To keep honest addresses from falling through, a state code followed by a ZIP code was already read, and "NY office" or "ON office" now read as New York and Ontario, while "on site" and "in office" still do not. A fresh fetch moved 8 items from the US count to nowhere wrong: 162 US, 8 unknown, 7 other, 1 Canada, 1 UK. The unknown ones that remain are mostly honest ("US or Canada - Remote", "Midwest", "Queens"). I added NYC, Sacramento and the Bay Area, which appeared several times and mean one place.

## 2026-11-30, the second adapter

Added the Lever reader beside the Greenhouse one. One polite request for the Eko Health board brought home seven postings; five went into the fixture, whole, and the tests were written against them before the reader existed. Lever answers with a bare list, so a JSON object, even a tidy error message, is treated as a failure, never as an empty board; a posting without id, title or link is passed over, and a board where every posting is passed over is called broken.

Notes from the bench. The posting gives only a two-letter country ("US") and a location like "Emeryville, CA"; the reader appends the country name for the United States, Canada, Britain and Korea, and never the bare code, which a later stage would take for California. No posting on the board carried a salary description, so that branch is proven by a test and not yet by the field. The reader does not classify; that stays with the later stages. No Lever employer is fetchable yet; that is for the employer list to decide.

## 2026-11-30, the third adapter

Added the Ashby reader beside the other two. One polite request for the Cognito Therapeutics board brought home twenty-two postings; five went into the fixture, whole, and the tests were written against them before the reader existed. Ashby answers with an object holding a list of jobs, so anything else is a failure and an empty list is an honest empty board. A posting marked unlisted is passed over without complaint; one without id, title or link is passed over as bad, and a board where every listed posting is bad is called broken.

Notes from the bench. The place is the main location followed by each secondary one, joined with semicolons, and the country from the address is added only when the text does not already name it; here it is a full name, so "Cambridge, MA - Hybrid" becomes "Cambridge, MA - Hybrid, United States", and a bare two-letter code is never appended. Two postings carried a pay range and it rides in the description as a last line. Before writing the reader I moved the three things the readers share (the string check, the ISO timestamp reader, the four country names) onto the common shelf, with nothing they say changed. No posting on the board was unlisted, so that branch is proven by a test and not yet by the field. No Ashby employer is fetchable yet; that is for the employer list to decide.

## 2026-11-30, the directory grows

Moved twenty-five boards that had been waiting for their readers. Each was asked once, through the polite door, by the same adapters the daily round uses. Before trusting a board I looked for the employer's own name in the postings, since the slugs had been found by trying likely spellings. Twenty-three passed and became fetchable (18 Ashby, 5 Lever), which makes 47 fetchable employers; the verify script found all 47 alive, none empty or failed, 1284 postings in all.

Notes from the bench. Two boards answered and were not who I meant. The `kernel` board is a company that builds software for AI agents, and not one of its twelve postings mentions brains; the `brainco` board belongs to "Brain Co.", an AI company, and none of its 47 postings mentions interfaces, wearables or EEG. I first kept them as links marked "identity not confirmed", then took both out of the list, since a link to the wrong company is worse than none; they are in the rejected table. The directory now holds 76 entries: 47 fetchable and 29 link-only (US 21, Korea 4, Britain 3, Canada 1). No board was only in continental Europe, so none was turned away; Big Health moved from Britain to the US, since its four postings today are all remote in the US. First run of the whole board with the larger list: 47 employers ok, 0 empty, 0 failed, and the link-only ones listed but never asked (31 on the day of the run, 29 once the two were removed); 1284 postings fetched, 321 matched (178 before). Matched by field, one posting may count twice: medical AI 163, neurotech 90, health product planning 53, UX design 37, academic neuroscience 7. By place: US 296, other countries 11, undecided 8, Britain 4, Canada 2, Korea 0. The board is still thin in the sciences and outside the US.

## 2026-11-30

The first two runs on GitHub failed at "Set up job": the `uv` setup action has no `v10` tag, only full ones such as `v10.4.0`. Both workflows now name `v10.4.0` exactly, and the test expects that tag while the other five actions keep their major tags.

## 2026-11-30, the sponsorship words meet real postings

Gathered the sentences about visas, sponsorship, work authorization and relocation from all 1284 postings of the 47 fetchable employers (served from the cache), 598 candidate sentences in all, and labelled 41 of them by reading, before the classifier saw any: 2 yes, 8 no, 31 unknown, from 26 employers, never more than 4 from one. First run, no tuning: 38 of 41 agree (0.93), no false yes. The classifier already stayed quiet on every "sponsor" that meant an event, a study or an executive sponsor.

Notes from the bench. Only one employer in the whole directory says plainly that it sponsors visas, and it says it twice and in two shapes (an answer "Yes" to a question about visa support, and a bare "Visa sponsorship" in a list of benefits); so the set holds 2 genuine yes and none were invented, and the test asks for 2. Both are read as unknown by the classifier, the safe way: the sentence splitter cuts the question from its "Yes", and a bare bullet says nothing on its own. I left them. One denial, "who do not now or in the future require sponsorship", was read as unknown; one new pattern in config/visa.yaml now reads it as no. After tuning: 39 of 41 agree (0.95), false yes 0. Hedged lines ("may be available", "can consider", "may be advantageous") stay unknown, as labelled.

## 2026-11-30, the board goes live

The board went up today. The first two runs on GitHub failed at "Set up job" because one action had no major version tag; I named its full tag, and the next two runs passed. On GitHub's own runner the round fetched 1,284 postings and 321 matched. The universities that run on Workday stay as links: their terms do not clearly allow reading, so they are listed and never asked.

## 2026-11-30, a second look at the whole board

A review walked the whole project on the day the board went live and rebuilt every label of the day's 1,284 postings from the wording that produced it. The structure held, but three labels did not. The "same sentence" rule for "sponsorship stated" and "paid" never saw a sentence in a list, because the page text was flattened before it was cut, so two neighbouring bullets could join into one claim; four sales postings were "paid" on a revenue figure. A question counted as an offer, and a price as pay. And the remote badge believed any stray "hybrid": nineteen published cards said Remote in the location and hybrid on the badge.

Mended the same day, each with its tests first. Text keeps its lines now, and the visa and pay rules cut sentences before anything is normalised; only an employer's own question answered Yes counts, and "costs", "tuition" or "customers" cancel weak pay words. The badge listens to the provider's own workplace type, then the location, then only a plain statement about the role. "Toronto, CA" is Canada again. The run learned to give up on a host that keeps failing and to stop asking after eight minutes, to leave out a posting with a strange link instead of losing the whole board, and to let stale postings fade and go after a week. The page says when the board is old, a weekly keepalive nudges the schedule, and cards that match only through the employer's standard paragraph wait behind a count.

Run once more against the live sources afterwards: 1,284 postings, 321 on the board, none dropped for a bad link. The badges moved from 140 hybrid, 73 remote, 37 on-site and 71 unknown to 98, 95, 41 and 87; four cards still name Remote in their location beside another value, each because the location also names a hybrid office or the provider itself says hybrid. Paid stayed at 245. Three Butterfly Network cards now read "no sponsorship", because their postings changed during the day; replayed on the morning's cached postings, the new rules change no visa label at all. 213 of the 321 cards match only in the description.

## 2026-11-30, a probe for the hosts this network cannot reach

Several of the sources the second season wants cannot be reached from the first development network, and none of them may be read by program before its robots rules, terms and feed have been looked at. So I built a small probe: a script and a workflow that, on a branch named `probe/...`, makes one request to each address in a list from a GitHub runner and commits the answers to that branch, where they can be read with `git fetch`. It keeps the house manners: the project's own User-Agent, two seconds between requests to one host, twenty seconds of patience, five redirects at most, one try and no retry. A refusal, a 404 or a dead host is written down as it happened and never raised, so one bad address leaves the others alone.

The workflow reacts only to pushes on `probe/**`, may write only the contents of the repository, never builds the board and never touches Pages. Tests first, as always: the answers are mocked, the workflow is read as data. What cannot be tried from here is the run itself; that waits for the first real probe.

## 2026-11-30, fewer ways to say yes

A second reviewer read the fix round and found the label rules still too willing. An applicant's question, "Does your current employer sponsor your visa? Yes", came out as sponsorship stated; a pay heading joined a referral bonus to "Salary"; a clinic open five days a week made a role on-site. Three rounds running, a rule written to keep a true label had let a false one in. So this time the rules went the other way: one shape of question can say yes, a limit on the next line cancels an offer, a heading counts only when it is the whole line, allowances and bonuses and memberships cancel pay words, and when the provider and the location disagree the badge says nothing. Every sentence the reviewers used now sits in one table that every later change must keep green; 37 of its first 118 entries failed before the rules moved, none after.

The live sources were read once more with a fresh cache. Against the morning's run: hybrid 98 to 95, remote 95 to 94, on-site 41 to 38, unknown 87 to 94; paid 245 to 240; sponsorship still 26 no and none yes; places unchanged. Two things the run showed went into the table as well: "onsite up to 3 days per week" had read as on-site, and a salary range written "$150,000 - 185,000" had lost its second dollar sign and with it the label. The true labels given up are written down: a salary "around $60,000 + bonus + equity", a table under "The salary range is as follows, depending on level:", headings "Base Pay Range" and "Hourly Range", "5 days a week in our Mountain View office", and the cards whose provider and location tell different stories.

## 2026-11-30, boards come into the model

The second season brings a second kind of source: job boards and feeds, whose postings are told from the employers' own wherever they appear. Nothing is read yet; this day only made room. A board is declared in config/boards.yaml (an empty list for now) and checked as strictly as an employer: hyphenated id, a feed that is an http(s) address, a direct feed that names its employer and a region, a board that names neither. A posting through a board carries its board's name, is "via <name> · not verified" on the card, and never reads as direct; one with no employer says "employer not stated" and one with no place stays unknown, because a board has no region to lend.

The empty employer was followed through every layer: the item, the export, the check before publishing, the page's own filter, which had to be shown to keep such a card. Yesterday's published board, which knows neither source_name nor boards, still validates and reads as before. One sample card from a board was added to the page's fixtures; the older tests count the employer cards only, so none of their expected values moved.

## 2026-11-30, the first board is read

NeuroStars, the neuroimaging forum, became the first board. Its robots rules let the jobs feed through and its terms say nothing against a program reading it; its posts carry a share-alike, non-commercial licence, so the board shows only the title, the link and its own name, and the body is read for matching and never leaves the machine. One request caught the feed (30 entries on the day); five whole items went into the fixture.

The adapter's first rule is that an answer must be a feed. A sign-in page, an error page, JSON, an empty body or a feed cut off in the middle each raise, so the board shows failed and keeps yesterday's postings as stale, as an employer does; only a real feed with nothing in it is empty. A posting with no title or no web link is passed over; a feed whose every entry is passed over is a failure. A board posting has no employer and no place unless the feed names one, so the live ones read "via NeuroStars" with the employer empty and the place unknown. A small surprise on the way: the feed library warns when asked for an updated time that a feed lacks, and the adapter's guard against odd entries swallowed the warning silently; the test run with warnings as errors caught it.

The daily run now reads the boards after the employers, through the same breaker (counted per kind), budget, bad-link drop and carry-over; a board whose kind has no adapter is reported as failed, never skipped. The real run: 48 employers fine, the NeuroStars row ok, 30 entries read, 17 of them matched a field (nearly all by the neurotech field, five by a title word). The test fixtures' board folder now carries an empty boards file, since a missing one is an error.

## 2026-11-30, the board reaches for Korea, Canada and the UK

Eleven employers came out of the research note, each one asked again who it was: the Greenhouse boards by their own name, the Ashby and Lever ones by their name in the postings, and all eleven answered as themselves. Three of them (FuriosaAI, KRAFTON, Cortica) were read fine and then sent away, because not one of their postings matched any field, and a Korean name on the list is no reason to keep a board that adds nothing to the page. Eight stayed: Faculty and Isomorphic Labs in London, Cohere and Waabi in Toronto, TwelveLabs, Sendbird and Coupang in Seoul, and Ai2 in Seattle. Six UK universities went in as links only, since their terms were not read and their visible vacancies fit poorly.

The whole board, run once: 55 employers fine, 2346 postings fetched, 390 exported (it was 321 before). By place: Korea 16 (from none), UK 16, Canada 2, with Coupang alone bringing 27 postings, 13 of them in Korea. Honest note: most of the new Korean and Canadian names are not health or neuroscience; they feed the design field and fill in the map. Canada is still thin, because the two Toronto boards leave their location unstated more often than not.

## 2026-11-30, the board stops judging and starts quoting

The reviewer came back with forty more sentences, and each one walked straight past the rules: "We sponsor conference travel; visa holders welcome" read as sponsorship offered, a phone stipend read as paid, three in-person nursing shifts a week read as hybrid. That was the fourth round in which a pattern written to catch one sentence let another through. So the rules that judged prose were taken out rather than mended. A card now shows what the posting itself says. That means at most two of its sentences about visas, quoted as written, with "sponsor" first and "visa" next and equal-opportunity and E-Verify boilerplate left out. Pay is quoted only from the employer's own pay field or from a line that starts with a pay heading. The remote badge comes only from the hiring system's setting and the location line. The one sentence still read for a fact is a plain "this role is unpaid". The sponsorship penalty in the score went with the verdict it relied on, and "hide no sponsorship" became "mentions visas only". The classifier lost a quarter of its length.

The standing table kept every old sentence and took in the new ones; it now says what is quoted, not what is concluded. Before the code moved, 85 of its 98 visa entries, 38 of 73 pay entries, 14 of 38 remote entries and 11 of 41 places failed; after, none. The places were plain parsing gaps: "Toronto, CA - Hybrid" and "Remote (Toronto, CA)" now find Toronto, and a bare "CA" or "Waterloo, CA" stays open between two countries. The feed parser is handed a stream now; before, a body that was only a file path was read from the disk.

The live run: 391 cards, 43 with a visa quote, 167 with a pay quote. Remote 95, hybrid 94, on-site 30, unknown 172. US 309, unknown 32, Korea 17, UK 16, elsewhere 15, Canada 2. The quotes are mostly what they should be: Butterfly's "will not provide immigration sponsorship of any kind", Doximity's "Visa sponsorship is not available for this role", Astera's "visa sponsorship may be available for qualified roles". A few are noise. "CPT" is a visa word to a student and a billing code to a clinic, and four health-data postings were quoted for the billing code, so the bare "CPT" gave way to the words "curricular practical training" (a student's "OPT/CPT" is still caught by OPT); "executive sponsors" sitting beside "work" brought in one more, and that one is left as the price of the rule. A sentence cut at "(e.g." showed that the splitter took the abbreviation for a full stop; it no longer does. Yesterday's board, with its old verdicts, was read as the previous one without complaint.
