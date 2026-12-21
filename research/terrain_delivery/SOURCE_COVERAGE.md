# Private pilot: which source to review next

A source gap is an unsuccessful lookup for an exact claim reference **after**
the outline was accepted. Do not group it with an unverified outline, an
incomplete answer, a policy refusal, or an offer that was never accepted.
A refusal for lack of evidence does not show that the claim is false.

## Record and prioritize

For a consented private exercise, log the corpus, edition requested, exact
reference (including its suffix), language, lookup outcome and review status.
Keep only a local opaque case ID, not a participant identity or conversation.
Separate ordinary requests from prepared controls and injected resolver failures.
Count distinct exercise IDs, not retries, and report the number of eligible
exercises alongside any rate. A pair of test cases does not establish which
references users request most often.

The next small regression set can reuse references observed in the private
pilot: `quran:49:6` (faithful but incomplete versus complete),
`muslim:2699a` (same draft with its exact passage available and then withheld),
and `bukhari:6114` (correct a contradiction, then recheck the full answer).
These are coverage probes, not a catalogue of missing sources or a ranking
of demand. The delivery fixture uses `quran:72:18` for the absent-source control.

## Admit a passage, not a search result

1. Identify the primary edition, stable locator, exact language and numbering.
   Do not substitute a nearby verse, another hadith suffix, or an untranslated
   original for a specific translation. Record the evidence for any crosswalk.
2. Have a reviewer compare the complete claim with the exact passage and fix
   the scope criteria before generating the draft. Record the edition and
   fingerprint of the reviewed material; a digest does not establish provenance.
3. Verify applicable rights for each intended use (private review, storage,
   redistribution) for both original and translation, and retain the basis.
   If redistribution is not cleared, do not commit the passage. If the intended
   review use is not cleared or the evidence is unavailable, retain only
   permitted metadata and keep the decision unverified. Index IDs, repeated
   web snippets, and internal summaries are not substitutes.
4. Re-run the same draft with and without the admitted passage; check the
   exact status, number of judge calls and credit. With no other changes, a
   resolver miss must cause `withheld/source_unverified`, no fidelity judgment
   and no points. With a passage, fidelity, scope and policy still apply.
