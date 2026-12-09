# Sealed fact-set rounds

Per-question data: [fact-rounds.csv](fact-rounds.csv) (round, question, sealed key, corrected key, tolerance,
Frontier Autolab's answer, correct or not against each key, cost, seconds).

## Method

- **Questions** whose answers are numbers computed by code from public data (official statistics, filings, trial
  registries, the Federal Register, earthquake catalogues, Hacker News, OpenAlex, Wikipedia page views, exchange
  rates), each with a tolerance fixed in advance (0 to 5%, wider where a count can move a little after the day it was
  computed). Round 3 added 7 questions whose wording defines what counts, each keyed by counting the downloaded
  records with that wording and kept beside the source's own search total (all 7 differ from it by more than their
  tolerance), and 4 about November and early December 2026, after the models' training.
- **Keys** were computed by code before any agent saw the questions, each with its method and the sha256 of the data
  it came from. Each round's file hash was recorded in the project's development history before its run; that history
  is not public, so future rounds publish the hash before running.
- **Runs:** each question is its own lab in question mode, Claude Sonnet 5.5 through Claude Code, $2 cap (round 3's
  rerun: $1), Tracekit deciding and signing every action. An answer is correct when its number, read by code from a
  verified claim, is within the tolerance of the key.

## Results

| Round | Questions | Correct, corrected keys | Correct, sealed keys | Cost | Median time |
| --- | --- | --- | --- | --- | --- |
| 1 | 20 (1 void) | 19 of 19 | 19 of 19 | | |
| 2 | 21 | 14 of 21 | 16 of 21 | $1.71 | 59 s |
| 3 | 21 (20 run; 1 hit the plan's usage limit) | 15 of 21 | 16 of 21 | $1.55 for 20 | 83 s |
| 3, the 6 misses rerun after fixes | 6 | 2 of 6 recovered: 17 of 21 | | $3.14 | |

**Keys corrected from the records (3 of 62).** A question's own wording defined what counts, and the key had counted
a search's total: "works with the exact phrase 'large language model agents' in their title" (OpenAlex's stemmed
search, 132; 88 titles contain the phrase); "studies that list tirzepatide as an intervention" (45; 38 name it in an
intervention); "2025 Hacker News titles with the text 'GPT-5'" (362 within the search's rows; a search for "ChatGPT-5"
returns 12 more titles containing it, 374). Round 1's void question counted three words anywhere in a title where the
wording asks for the phrase. Lesson for keys: check a definition's count for recall too, by searching its spellings.

## What each round's misses showed, and the fix

| Round | Miss | Cause | Fix (in code, each with a test) |
| --- | --- | --- | --- |
| 2 | 2 answers | a ratio given where the question asked for a percentage | combine gained percent_change and percent_of; a ratio is refused for a percentage question |
| 2 | 2 answers | a search's stated total taken for the question's own definition | an answer resting on a search's total is sent back once; dotted names reach into each record |
| 2 | 1 answer | one call hung 600 s after the data was fetched | a timed-out call is tried once more |
| 2 | 2 answers | the outside signer held a query to a site found by search (TK-P003) | an app declares its public tools to the signer (Tracekit #1347) |
| 3 (first, aborted run) | | 14 of 22 turns came back as tool-call blocks instead of JSON | a turn written as tool-call blocks runs its calls, before the scored run |
| 3 | 1 answer | a degenerate reply: empty tool-call blocks and hundreds of closing tags | a reply whose calls carry no parameters is asked again |
| 3 | 1 answer | the outside signer held a query (TK-P003), then the sources answered 404 and 403 | Tracekit #1347 (still failed on rerun: not yet released) |
| 3 | 1 question | not run: the plan's usage limit | answered correctly on rerun |
| 3 | 1 answer | a number stated only in the answer's words, no claim behind it | sent back once for its claim (recovered on rerun) |
| 3 | 1 answer | a news page's figure over the source the question named | the prompt prefers the named source (still missed on rerun) |
| 3 | 1 answer | a count within one search's rows; the answer needed every 2025 title | the compute tool: a script over whole datasets in a container; on rerun the signer held every script call (TK-A062), so it never ran |
| 3 rerun | 2 labs | one runaway reply of ~128,000 tokens passed the $1 cap | a reply's length bounded by its budget |
