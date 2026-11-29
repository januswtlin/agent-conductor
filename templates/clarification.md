<!-- The form of a question an agent cannot decide from the files. A worker sends it with
dispatch_ask; the lead uses the same form for each item of its list to the director (one list at
most once a day, at most five questions). It is not an issue: the team opens no issues for its own
work. Once answered, the answer is written into the story, the feature's design.md or a decision
record, and that pull request is merged. -->

**Question** · role: ___ · story: NNNN-NN · commit: ___

**Question.** One sentence that can be answered.

**What I found.** The files, lines or behaviour that make it unclear.

**Why it goes to the director**, for the lead's list: a user would notice it and it costs more than
about a day to reverse / it touches a high-risk story's acceptance / the records contradict each
other / an architecture choice costly to reverse.

**Options.**

| Option | What it means for the user | What it means for the code | Cost in days | Cost to reverse |
|---|---|---|---|---|
| A | ___ | ___ | ___ | ___ |

**My recommendation, if any, and why.**
