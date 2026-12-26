# Code in a text

Six forms for showing code. Each is plain Markdown, so it reads well in any viewer, and `render-page` makes a card of it.

## Which form

| The reader asks | Form |
|---|---|
| How does this code work? What does this setting or this field mean? | [Code with hints](#code-with-hints) |
| What changed? | [A diff](#a-diff) |
| How should I write it? What was it like before? | [A pair](#a-pair) |
| What happens when I run it? | [A command and its output](#a-command-and-its-output) |
| How does a call get through these files? | [A walk](#a-walk) |
| What does this test prove? | [A test](#a-test) |
| Where is it, or what is it called? | No block: the name in backticks, with its link |

**Show code where the lines themselves are the evidence.** When the claim is how parts fit together, draw it with `draw-figures`. A block that no sentence needs is left out.

## Code with hints

A label, the block, and right under it a numbered list. **Each hint opens with a piece of code copied from the line it is about,** and the page puts it in a bubble under that line, with the tip on the piece. The list's numbers are not shown: the place says which line a hint is about.

````markdown
[`src/pay/retry.py:41-46`](https://github.com/acme/shop/blob/3f2c1ab/src/pay/retry.py#L41-L46)

```python
def charge(order, key):
    for attempt in range(3):
        reply = bank.post(order, idempotency_key=key)
        if reply.status != 503:
            return reply
        time.sleep(2 ** attempt)
```

1. `idempotency_key=key` makes the retry safe: the bank charges an order once for each key, however often it is asked.
2. `!= 503` retries only when the bank is busy. A declined card comes back at once.
3. `2 ** attempt` waits 1, 2, then 4 seconds. The last wait is wasted: no attempt follows it.
````

**Choose the lines before you write a hint.** The page colours the lines in the list and dims all others, so the list says which lines matter. Name the one thing the section claims, and find the line that makes it true: that line is always in the list, however plain it looks. Then add the few without which it cannot be followed.

- **A line that matters and needs no explaining** gets an item that is the piece alone. The page colours the line and draws no bubble:

```markdown
1. `bank.post(order, idempotency_key=key)`
2. `!= 503` retries only when the bank is busy.
```

- **An odd or interesting line that the claim does not rest on** is not in the list, even when there is much to say about it.
- **In a diff** the list holds lines with a `+` or a `-`: the code that makes the difference, not a comment about it or an unchanged line near it.
- **In a walk** it holds the line that does this stop's work, and the call that leads to the next stop when that is shown.
- **At most a third of the lines** of a block of more than six. When all are coloured, none is.

**A good hint says what the line does not say itself:** why it is there, what breaks without it, what a value means, what a caller would get wrong. "Loops three times" retells the code and is left out.

**It says no more than the file or a run shows.** How another system behaves, what "only" or "never" happens, which risk is the main one: check it, or leave it out.

- **The first sentence says the point.** The page shows it dark and lets the sentences after it step back, as it does with the lines that carry no hint.
- **Two to five items for a block,** in the order of the lines, each hint one or two sentences.
- **The piece is the smallest one that stands on one line only.** When it stands on two, copy more of the line. A line that repeats whole (`return None`) is taken in order.
- **At most about 25 lines.** Leave out what no hint and no sentence needs: a line of dots (`# ...`) marks the gap, and the label names each part (`retry.py:41-46, 60-63`).
- **A whole file is linked, not shown, also when the request names it.** A reader who asks for a file wants to understand it: show the parts that the text explains, each with its lines, and link the file once for the rest. Say in the report which lines are shown. Cutting the file into blocks one after the other is showing it whole.

## A diff

A label with the path, then a `diff` block copied from `git diff`, with its `@@` line: the page takes the line numbers from it. In a line that was replaced by one like it, the words that differ stand out.

**A diff has hints too:** one on each change whose reason the line does not show. The page shows what changed; the hint says why, or what it does to a caller. The piece is copied without its `+` or `-`. When the same piece was added on several lines, copy just that: all of them are coloured, and the bubble stands at the first.

````markdown
`src/pay/retry.py`:

```diff
@@ -44,3 +44,3 @@ def charge(order, key):
-        if reply.status == 200:
+        if reply.status != 503:
             return reply
         time.sleep(2 ** attempt)
```

1. `reply.status != 503` stops the retry of a declined card, which had blocked 40 cards in a day.
````

Show the hunk that carries the change, not the whole diff. Imports, renames and tests get a sentence.

## A pair

Two labelled blocks with nothing between them: Before and After, or Avoid and Prefer. They stand side by side where both fit, so keep them short and alike in all but the point. The sentence above says what differs. Avoid gets a cross and Prefer a check; Before and After get neither.

````markdown
Avoid:

```python
if status in (200, 201, 204):
```

Prefer:

```python
if reply.ok:
```
````

For a change to real code a diff is shorter. A pair is for a rewrite where a diff would be all red and green.

## A command and its output

A `console` block. A line that starts with `$ ` was typed, the rest came back. Cut the output to the lines that matter, with a line of dots for the rest, and add a hint to the line the reader should look at.

````markdown
```console
$ make test
...
FAILED tests/test_retry.py::test_declined - assert 3 == 1
1 failed, 212 passed in 8.41s
```

1. `assert 3 == 1` is the bug: the card was asked three times, and once was right.
````

## A walk

One path through the code, with a part for each stop, at most seven. **Number the stops in their headings,** all at one level: `## 1. The command line becomes a call`, `## 2. ...`. The page then lists them before the first and says at each how many there are (2/5), so the text holds no such list. A part that is no stop (what to know first, where to read next) gets no number.

Each part is one sentence that says what arrives here, then code with hints. The last hint, or a sentence, names the next stop. Say first which run is followed ("one order whose bank is busy"); a branch it does not take gets no part.

## A test

Code with three hints: what is set up, the one call that is tested, what is compared. The sentence after it says what the test does not show.

## The label

The line right above the block: a path with its lines, as code or as a link, alone or with a few words (`Before, src/a.py:12-20:`). A sentence is no label: put it in the paragraph before. A diff always has a label. **The lines are numbered from it, so it names exactly the lines shown.** Read them from the file; a label that does not fit is warned of, and the block then has no numbers.

**Copy code from the file, letter for letter.** Change no name, fix no fault, add no comment: what you have to say is a hint.
