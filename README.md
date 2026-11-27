# ExpressAI — revised Phase 1

A **single Streamlit application** for picture-based English communication. Python service modules call Groq directly for sentences and gTTS for English MP3 speech. No FastAPI process, backend URL, or separate frontend is needed.

The 70 reviewed ARASAAC pictograms, stable IDs, ten categories, attribution records, acquisition script, and theme were reused. The missing application source was reconstructed. Both supplied scope documents are unchanged.

## Start

From the project directory, using Python 3.11 or newer:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.port 8501
```

Open **http://127.0.0.1:8501**. If an older ExpressAI process is running, stop it with Ctrl+C and start this command in a fresh terminal. The old port-8000 API server is no longer used.

Enter a Groq key in the sidebar and click **Connect**. Select a model from **Sentence model → Choose a Groq model** at the top of the main panel. Use **Refresh models** to reload availability. The app distinguishes invalid keys, connection failures, and valid keys with no compatible models.

By explicit user instruction, this implementation keeps **user-entered keys**, overriding the revised scope document's environment/Streamlit-secrets requirement. It never loads `GROQ_API_KEY` or any other server-configured key. Keys exist only in the browser input while entered, the current Streamlit session, and requests to Groq; they are never saved to disk or shared between sessions. Disconnect clears the stored credential and input.

Supported sentence models are `openai/gpt-oss-20b` (default) and `openai/gpt-oss-120b`, filtered against Groq's live model list. Model discovery does not guarantee a project's permission to generate with a listed model; permission errors preserve the message and offer a model change. The previous Llama-only list was removed because those models were retired for free/developer accounts. See [Groq deprecations](https://console.groq.com/docs/deprecations) and [structured outputs](https://console.groq.com/docs/structured-outputs).

## Communicate

1. Choose pictures in any category. Repeated clicks add independent occurrences.
2. Arrange the message with Move left, Move right, Remove, or Clear pictures.
3. Click **Generate sentence**, then review or edit the result.
4. Optionally click **Generate alternatives** beside the sentence. Each click requests up to three new interpretations.
5. Click **Confirm sentence**, or **Use and confirm** beside any earlier alternative.
6. Click **🎤 Read aloud**. If autoplay is blocked, press Play in the native player. Native replay and repeated Read aloud reuse the cached audio.

The microphone symbol means text-to-speech, never recording. Confirmed English speech works even after disconnecting Groq. The board also works without a key; initial sentence generation needs Groq.

Messages may contain up to 4,000 characters and selections up to 100 pictures. A changed picture sequence clears alternative history, confirmation, and audio, while leaving the previous draft visibly marked outdated. Regenerate or explicitly review and reconfirm that draft. Editing or regenerating invalidates confirmation and audio but preserves alternatives for the same picture sequence. A failed request preserves the previous message and confirmation.

## Alternative history

The current session retains initial/generated sentences, accepted alternatives, manually edited text, and rejected candidate meanings for the current ordered picture sequence. All accepted alternatives remain selectable. History survives model changes, regeneration, confirmation, edits, and ordinary reruns; changing the picture sequence resets it.

Each request sends the complete exclusion history to Groq. A structured candidate-generation call proposes at most three interpretations. Local normalized-text/meaning filters remove duplicates, and a second structured Groq call reviews remaining candidates for semantic novelty and support from the pictures. An empty response is valid. No clarification conversation is forced.

The app never invents extra alternatives to fill a quota and never automatically requests another batch. There is no application limit on the number of clicks. “No further distinct interpretations found” leaves earlier options and the request button available. A provider context-limit error retains all history rather than silently truncating it.

Semantic deduplication is **best-effort**. The second model call is an additional check, not proof of novelty or intended meaning. User review and confirmation remain essential. The app may return no alternatives for an unambiguous message even when many paraphrases are possible.

## Speech and privacy

- `gTTS` receives the exact confirmed text with English selected, writes to an in-memory `BytesIO`, and returns MP3 bytes. The app does not rewrite, translate, save, or use an LLM to transform speech text. gTTS handles its own tokenization and synthesis; the former Orpheus chunker/WAV assembler is gone.
- gTTS needs internet access and uses an unofficial Google Translate speech interface without a separate key. Requests have 5-second connect and 30-second read timeouts per request; long text can require several internal requests.
- Only completed audio is cached. Partial failures never publish incomplete speech. Text remains accessible and Read aloud allows retry.
- Audio is tied to the confirmed text, picture revision, English language, and speech settings. Changes invalidate it. Playback is requested only after Read aloud; generation, confirmation, and unrelated reruns do not request playback.
- Ordered keywords/categories, drafts, and exclusion history are sent to Groq. Confirmed text is sent to Google's speech interface. Pictogram image files stay local. Provider data policies apply to those requests.
- The app stores no messages, keys, or audio on disk. Streamlit holds session state and served audio in memory. Reloading/closing the session may lose the work. Do not enable third-party SDK debug logging for private messages or credentials.

This is a localhost academic prototype without accounts or public-hosting security controls. Phase 2 multilingual speech, stop/speed controls, databases, persistent conversation history, and speech recognition are not implemented.

## Source layout and interfaces

| Component | Responsibility |
| --- | --- |
| `app.py` | Native Streamlit controls, explicit actions, stale-result checks |
| `expressai/state.py` | Pure message transitions, history, confirmation, audio invalidation |
| `expressai/services.py` | Direct Groq model discovery, generation, semantic review, safe errors |
| `expressai/speech.py` | English gTTS → in-memory MP3 |
| `expressai/schemas.py` | Validated results, sentence records, supported model IDs and limits |
| `expressai/library.py` | Existing local metadata/image validation |

Service interfaces: `list_models(key)`, `generate_sentence(key, model, items)`, `generate_alternatives(key, model, items, current_text, history)`, and `synthesize_english(confirmed_text)`. No HTTP API endpoints are exposed. The UI owns the confirmation snapshot and checks it again before publishing synthesized audio.

## Pictograms: already bundled

There is no need to download or review the same 70 images again. Validate locally:

```sh
python scripts/download_pictograms.py validate
```

For a deliberate future library revision, `python scripts/download_pictograms.py candidates` creates cached search results and contact sheets. Visually review candidates, update `data/approved_pictograms.json`, and run `python scripts/download_pictograms.py finalize`. Do not accept the first search result automatically. The script is a setup utility, never called by the running board.

Per-image attribution and ARASAAC IDs remain in `data/pictograms.json`; visual decisions remain in the approval manifest. See [asset attribution](assets/pictograms/ATTRIBUTION.md). Assets are noncommercial CC BY-NC-SA, attributed to Sergio Palao / Government of Aragón. Preserve their attribution and applicable share-alike obligations. [ARASAAC terms](https://arasaac.org/terms-of-use)

## Verification

```sh
python -m pytest -q
python scripts/download_pictograms.py validate
python -m pip check
```

Tests use mock providers and do not consume credits. They cover current model discovery, exact ordered payloads, structured results, safe errors, repeated alternatives, full-history exclusions, semantic-review contracts, session transitions, confirmation, MP3 synthesis, caching, and Streamlit interactions. Mocked semantic responses do not establish real-model quality.

Optional live checks:

```sh
python scripts/smoke_test.py --speech-only
python scripts/smoke_test.py
```

The full smoke test asks for a key with hidden input, makes billable Groq requests with synthetic examples, and checks gTTS output in memory. It never speaks automatically, saves the key, or saves audio. The speech-only check makes no Groq calls. Use the app for listening and browser checks. See [verification status](docs/VERIFICATION.md) for acceptance gates still requiring manual/live verification.

## Troubleshooting

- **No compatible models:** verify account permissions and click Refresh models. New model IDs must be reviewed for structured-output support before adding them to the allowlist.
- **Groq error:** reconnect or change models as indicated; selections and previous text remain intact.
- **No new alternatives:** there may be no additional supported meanings. Earlier alternatives remain available. Paraphrases are intentionally excluded.
- **Context limit:** history is retained. Do not clear the message unless you intentionally want to start over.
- **Speech error:** check internet connectivity and retry. gTTS availability is independent of Groq and does not require a key.
- **No sound:** press native Play, check volume and device output, and check browser autoplay restrictions.
- **Missing library:** run the validation command. Restore only missing files; existing assets should not be redownloaded by default.
