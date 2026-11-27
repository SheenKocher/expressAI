# Revised Phase 1 verification

## Reuse and change ledger

| Requirement | Treatment | Evidence / check |
| --- | --- | --- |
| M1 single Streamlit process | Changed; reconstructed missing app | No application HTTP client/backend; direct-service AppTests |
| M1 user key and model choice | Explicit user override | Session-only masked key; no environment fallback; current-model tests |
| M2 local pictograms | Reused unchanged | 70 images, stable IDs, ten categories, existing review notes and attribution |
| M2 downloader and theme | Reused unchanged | Loader restored so existing validation command runs |
| M3 ordered repeated selections | Reconstructed from retained tests | Occurrence IDs, movement/removal/clear and rerun tests |
| M4 sentence generation | Changed to direct current-model Groq calls | SDK contract, negation instruction, ordered payload and invalid-output tests |
| M5 alternatives | New cumulative behavior | Full-history exclusions, local dedup, semantic-review ID validation, retention/reset tests |
| M6 review and confirmation | Reconstructed and extended | Edit/regenerate/selection invalidate audio; earlier alternatives remain selectable |
| M6A speech | Changed to gTTS MP3 | Exact input, BytesIO, failure/caching and disconnected-Groq tests |
| Documentation/smoke test | Updated for one process | No backend startup required; opt-in direct live checks |

Both user-supplied scope documents remain unchanged. The credential override is intentional: the user enters the key; none is configured on the server. Streamlit necessarily holds that user-supplied key in session memory while forwarding requests to Groq.

## Automated acceptance

Run the full pytest suite, local asset validation, and dependency check. Streamlit AppTest verifies the main-panel dropdown, alternative accumulation, failure preservation, no speech before confirmation/action, cached replay, speech after Groq disconnect, and stale generation rejection.

The semantic-review tests verify that reviewer decisions are enforced; they do not assert that a real model always makes correct semantic judgments. No test compares live model wording to one mandatory exact sentence.

## Live Groq acceptance — requires a user-provided key

- Verify both available dropdown models can generate with the user's account.
- I / want / water produces a water request.
- I / pain / head expresses head pain without adding a diagnosis or other symptoms.
- I / not / want / food preserves the negative meaning.
- Request alternatives repeatedly for ambiguous selections: retain older choices, reject paraphrases, and avoid unsupported meanings.
- For unambiguous selections, accept zero alternatives; do not force a quota.
- Confirm failure/retry behavior with unavailable model permissions and interrupted connectivity.

No live Groq key has been supplied for this implementation session. These checks must remain open until performed.

## Speech and browser acceptance

- Decode/listen to a short message, a manually edited message, and a message over 200 characters.
- Confirm correct words and intelligible English across gTTS's internal token boundaries.
- Test keyboard-only picture selection, categories, movement/removal, generation, alternative choice, confirmation, and Read aloud.
- Verify visible focus, image labels, audio-player label, large touch targets, and readable contrast.
- Check narrow/mobile layout and 200% zoom for wrapping, overlap, and reachable controls.
- In Chrome and Safari, verify no speech on generation/confirmation/reruns; only Read aloud requests playback. Verify the native Play fallback when autoplay is blocked.
- Edit text/change pictures and verify stale audio is removed; verify no microphone permission prompt.

Browser and live-provider results are recorded below after execution. Unavailable tooling does not count as a passing gate. Phase 1 should not be declared fully accepted until live semantics, listening, and browser checks are completed.
