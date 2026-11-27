# ExpressAI – Project Scope

**Domain:** Assistive technology, AI and social inclusion

ExpressAI is a web-based assistive communication prototype that converts user-selected pictures and keywords into meaningful sentences and audible English speech in Phase 1, with multilingual speech added in Phase 2. Users retain control over the message communicated.

## Development roadmap

```mermaid
flowchart TD
    subgraph P1[Phase 1 - English only]
        M1[Basic project setup] --> M2[ARASAAC pictogram acquisition and Streamlit picture board]
        M2 --> M3[Picture selection and sentence builder]
        M3 --> M4[Grok sentence generation]
        M4 --> M5[On-demand alternative sentences]
        M5 --> M6[Review, edit and confirm]
        M6 --> S1[Microphone button: read selected English sentence aloud]
    end
    subgraph P2[Phase 2 - Multilingual speech]
        M7[Language selection] --> M8[Sentence generation in selected language]
        M8 --> M9[Sarvam AI Bulbul integration]
        M9 --> M10[Speak, stop, replay and speed controls]
    end
    S1 --> M7
```

## Phase 1 – Picture-based communication (English only)

### M1. Basic project setup
- Set up a Python Streamlit frontend and retain the Python FastAPI backend for AI service integration. Configure the backend URL in the Streamlit application. No standalone HTML, CSS or JavaScript frontend is required.
- Allow the user to enter the groq API from frontend and use it . Provide a drop down for the user to select the valid groq model. 
- Establish a local pictogram library and JSON metadata with stable IDs, English keywords and categories. Use appropriately licensed images and provide attribution.

- Use `st.session_state` to preserve picture selections, sentence drafts, alternatives and confirmation status across Streamlit reruns.

### M2. ARASAAC pictogram acquisition and picture board

1. Define 60–80 English keywords across categories such as food, emotions, actions and basic needs.
2. Write a one-time Python script (`scripts/download_pictograms.py`) to download corresponding pictures using the [ARASAAC API](https://api.arasaac.org/v1/pictograms/en/search/water). Review the matching pictograms before selecting them; handle missing results and download failures.
3. Store pictures locally under `assets/pictograms/`, alongside a JSON metadata file (`data/pictograms.json`) mapping stable IDs, pictures, keywords and categories. Retain the ARASAAC pictogram ID and attribution information. Observe the applicable licensing requirements.
4. Render the interactive picture board using Streamlit, loading images and metadata from local files rather than calling ARASAAC at runtime.
5. Send selected keywords, in selection order, rather than images, to Grok for sentence generation through the existing backend (implemented in M4).

```mermaid
flowchart TD
    V[Define 60-80 keywords and categories] --> D[One-time Python download script]
    API[ARASAAC API] --> D
    D --> R[Review and select matching pictograms]
    R --> L[Local images and JSON metadata]
    L --> S[Streamlit interactive picture board]
    S --> K[Ordered selected keywords]
    K --> G[Grok sentence generation]
```

**M2 acceptance criteria:** A curated library of 60–80 keywords is mapped to reviewed local pictograms and valid JSON metadata; the Streamlit board renders without runtime ARASAAC calls, and selections provide ordered keywords for M4. Images are not sent to Grok.

- Display categorised pictures with English labels using Streamlit columns, images and buttons with stable widget keys.
- Include people, actions, basic needs, emotions, health, body parts, objects, places and common responses.
- Provide large, keyboard-accessible cards with visible focus and selection indicators.

### M3. Picture selection and sentence builder
- Allow multiple selections, including repeated pictures, across categories.
- Display selected pictures in order in a dedicated message-building area.
- Allow individual removal, rearrangement and clearing all selections.
- Disable generation when no pictures are selected.

### M4. AI-powered sentence generation
- Send ordered keywords and categories to Grok through the backend, never the image files.
- Generate one concise, natural English sentence by default.
- Preserve meaning and negation; avoid unsupported symptoms, emotions, diagnoses or gender assumptions.
- Validate the response structure. Preserve selections on failure and provide a retry option.

| Selected keywords | Example output |
|---|---|
| I, want, water | I want some water. |
| I, pain, head | My head hurts. |
| I, not, want, food | I do not want food. |

### M5. On-demand alternative sentences
- Provide a Generate alternatives action for the same selected pictures.
- Return up to three distinct, plausible alternatives without changing the selected pictures.
- Do not force a clarification conversation or automatically generate alternatives on every request.
- If no genuinely different interpretation exists, do not invent one.

### M6. Sentence review, confirmation and English read-aloud
- Allow users to accept the current sentence, select an alternative, manually edit, modify pictures or regenerate.
- Keep the current sentence visible during review. Changing pictures or editing text invalidates any previous confirmation.
- Accepting the generated sentence or selecting an alternative marks it as confirmed.
- Once the user selects and confirms an English sentence, provide a microphone-icon button labelled **Read aloud** beside it. Clicking the button uses text-to-speech to read the exact confirmed sentence aloud in English.
- Enable the button only when a sentence is confirmed. Do not automatically play generated sentences; playback starts only when the user clicks the button.
- The microphone icon is a read-aloud control, not a voice-input feature; it does not record audio or request microphone access.
- Invalidate previous audio when the text or selected pictures change, and require confirmation before reading the updated sentence. Preserve the confirmed text if speech generation fails and allow retry.
- Choose and integrate an English-capable text-to-speech service for Phase 1; the provider is to be determined during implementation.

**Phase 1 acceptance criteria:** A user can select pictures, generate an English sentence, request alternatives, edit or regenerate it, explicitly confirm the intended message and click the microphone-icon **Read aloud** button to hear that exact sentence in English. Unconfirmed sentences cannot be played. API errors do not erase selections or the confirmed text, and speech failures allow retry.

## Phase 2 – Multilingual text-to-speech

### M7. Communication language selection
- Introduce a preferred communication language. Proposed initial languages: English, Hindi, Tamil and Bengali; final regional language choices are subject to confirmation.
- Keep picture identifiers and images consistent across languages; provide translated labels.

### M8. Multilingual sentence generation
- Extend Grok generation and alternative generation to the selected language.
- Allow review, editing and confirmation in that language.
- Changing language invalidates the previous confirmation and audio; regenerate or edit the sentence before confirming again.
- Validate representative outputs with native speakers where possible.

### M9. Sarvam AI Bulbul integration
- Integrate Sarvam AI's Bulbul text-to-speech model through the backend.
- Send the confirmed sentence and matching supported language code to the speech API.
- Return playable audio to the frontend. Keep the API key server-side.
- Never automatically speak an AI-generated sentence without explicit user approval.
- Preserve the confirmed text if speech generation fails; provide a retry option.

### M10. Audio playback controls
- **Speak:** generate and play audio for the confirmed sentence.
- **Stop:** stop current playback.
- **Replay:** replay existing audio without another API request when available.
- **Speed:** adjust speaking speed using supported synthesis parameters or browser playback controls.
- Invalidate cached audio when the confirmed text or language changes; also invalidate it if synthesis speed changes.

**Phase 2 acceptance criteria:** A user can generate and confirm a sentence in a supported language, hear it in that language, stop and replay it, and adjust playback speed. Speech failures leave the text accessible.

## Application workflow

```mermaid
flowchart TD
    A[Open ExpressAI] --> B[Select pictures]
    B --> C[Build ordered keyword sequence]
    C --> D[Generate sentence using Grok]
    D --> E[Review sentence]
    E --> F{User action}
    F -->|Alternatives| G[Generate alternatives for same pictures]
    G --> E
    F -->|Edit| H[Manually edit sentence]
    H --> E
    F -->|Modify pictures| B
    F -->|Regenerate| D
    F -->|Accept| I[Confirmed sentence]
    I --> J[Phase 1: Click microphone / Read aloud]
    J --> O[Generate and play English speech]
    I --> K[Phase 2: Speak in selected language]
    K --> L[Sarvam AI Bulbul]
    L --> M[Generated audio]
    M --> N[Play / Stop / Replay / Adjust speed]
```

## Technology stack and architecture

| Component | Technology |
|---|---|
| Frontend | Python Streamlit |
| Backend | Python FastAPI |
| Sentence generation | Grok API |
| Speech synthesis (Phase 1) | English-capable text-to-speech service; provider to be selected during implementation |
| Speech synthesis (Phase 2) | Sarvam AI Bulbul |
| Picture library | ARASAAC pictograms downloaded once; local image assets and JSON metadata |
| Session management | Streamlit `st.session_state` |
| Audio playback | Streamlit audio player; custom component only if required |
| Configuration | Server-side environment variables |
| Database and authentication | Not required |

```mermaid
flowchart TD
    U[User] --> S[Python Streamlit frontend]
    S <--> ST[Streamlit session state]
    R[ARASAAC API - setup only] --> D[One-time Python download script]
    D --> P[Local pictograms and JSON]
    P --> S
    S <--> B[Python FastAPI backend]
    B <--> G[Grok API - sentence generation]
    B <--> E[English text-to-speech - Phase 1]
    B <--> T[Sarvam AI Bulbul - Phase 2]
    S --> A[Audio playback - Phases 1 and 2]
```

### Streamlit implementation requirements

- Preserve ordered picture selections and sentence drafts across widget-triggered reruns.
- Make external API requests only on explicit generation, regeneration, alternatives, Read aloud or Speak actions, not on every rerun.
- Keep generated audio bytes in session state for replay; invalidate them when the confirmed sentence, language or synthesis speed changes.
- Use `st.audio` for basic playback. Verify whether the installed Streamlit version provides the required playback controls. A minimal custom audio component may be required for explicit stop/reset, replay or playback-rate controls if native controls are insufficient. Alternatively, implement speaking speed through supported Bulbul synthesis parameters.
- Verify keyboard navigation, accessible names, focus visibility and responsive layout in the actual Streamlit interface rather than assuming framework-level accessibility.

## Cross-cutting requirements

- Responsive interface, large touch targets, semantic controls, keyboard navigation, visible focus and adequate contrast.
- No mandatory typing for the primary picture-based workflow.
- Keep API keys private; avoid unnecessary logging or storage of personal messages.
- Test picture selection, negation, alternative generation, confirmation, API failures, Phase 1 English read-aloud and Phase 2 multilingual speech intelligibility.
- Verify provider model versions, language support, API parameters and pictogram licensing during implementation.

## Out of scope for these two phases

Quick communication board, favourites, user accounts, database, conversation history, custom model training, speech recognition, sign language recognition, eye tracking and offline AI inference are deferred.

## Scope assumptions

The frontend is Python Streamlit as requested. The existing FastAPI backend and Grok integration are retained; a separate backend was not newly requested but is preserved from the previous scope. Phase 1 includes English text-to-speech through a microphone-icon Read aloud button after sentence selection and confirmation; the English speech provider remains an implementation decision. Native Streamlit playback capabilities must be verified during implementation; a small custom component may be necessary for the required playback behavior. Phase 2 includes multilingual text generation and language selection because speech synthesis alone cannot translate an English sentence. The initial regional languages are proposed, not explicitly selected by the user. This is a prototype, not a clinically validated AAC system.
