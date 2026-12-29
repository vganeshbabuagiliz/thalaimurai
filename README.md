# Thalaimurai · தலைமுறை

**Every object has a story.** A private, mobile-first family museum, built for the Sarvam Year-End Hackathon's *Call Family More* track.

A brass lamp, an old wedding invitation, a photograph: every family keeps objects whose stories live only in a relative's memory. Thalaimurai turns each one into a reason to call that relative, and keeps what they say, in their own voice.

## Demo video

[Download the 79-second phone-view walkthrough](docs/demo/thalaimurai-demo.mp4?raw=true). Recorded from a local test build with real Sarvam calls. The family data is made up, the object is a drawing and the relative's voice is AI-generated. No sound; captions on screen; AI waiting time shortened.

## How it works

1. **Add an object.** Photograph it and say what you already know.
2. **Get questions.** AI suggests what to ask, in Tamil and English. You edit them.
3. **Invite a relative.** Share a private link. They need no account: they listen to the question, then record or type an answer.
4. **Review.** The relative checks the transcript before submitting it.
5. **Publish a story.** AI drafts it from the reviewed answers. Nothing is shown to the family until you approve it.
6. **Ask the next person.** What is still unknown becomes the next question.

Family members you invite can read the story, play the original recordings, explore how people, places and dates connect, and open an exhibit by scanning its QR code.

## What makes it trustworthy

- **Every statement has a source.** Each claim points to a quote from a relative's answer.
- **Disagreements stay visible.** If one person says 1978 and another 1982, both are kept. No winner is picked.
- **Unknown stays unknown.** Gaps are shown as gaps, not filled in.
- **A person approves.** AI checks can be wrong, so the curator reviews every story.
- **Private by default.** Only invited family can see a museum. A QR code alone grants nothing.
- **Consent first.** Recording needs consent, and an answer can be removed later, along with what was built from it.
- No face recognition, no voice cloning, no invented memories.

## Sarvam AI

| Model | Used for |
|---|---|
| Sarvam 105B | Suggesting questions, drafting stories and checking them against their sources |
| Bulbul (text to speech) | Reading questions aloud in Tamil and English |
| Saaras (speech to text) | Transcribing recorded answers |

## Built with

Next.js and TypeScript (installable web app) · FastAPI · PostgreSQL with Apache AGE (evidence graph) · private Azure Blob Storage · email OTP sign-in

## Try it

Open **[thalaimurai.agiliztech.ai](https://thalaimurai.agiliztech.ai)**. Choose **Try the demo** to explore a fictional museum without an account. It is read-only, uses prewritten accounts and labelled synthetic voices, and makes no AI calls while browsing.

For hands-on testing, sign in with an email OTP and create your own private museum. Any verified email may create one until **5 January 2027 at 7:30 PM IST**. After that, creation requires the operator allowlist; existing museum access continues. Signing in never grants access to another family's museum. Use synthetic or consented material for testing.

To run everything locally (Windows, Node 22+, Python 3.12, PostgreSQL), follow the [setup guide](docs/SETUP.md#start-locally-on-windows).

For production Docker UI/API setup on an Azure D2als_v6 VM with Key Vault, private Blob, Azure PostgreSQL/AGE and email OTP, see the [VM deployment runbook](deploy/vm/README.md). Configuration templates contain no credentials; keep filled `.env`, `.env.kv`, local data and private keys out of Git.

Prerequisites: Node.js 22+, Python 3.12 and an AGE-enabled PostgreSQL database. The [setup guide](docs/SETUP.md#verification) includes API/web tests, TypeScript/build checks and optional live integration checks. Live checks may use provider credits; unit tests use mock providers.

## Where it stands

A deployed hackathon build with live HTTPS, email OTP, private Blob and native AGE checks. The latest API suite has 177 passing tests. Full hosted private-family end-to-end acceptance, physical-phone recording/installation/private QR, fluent Tamil review, accessibility and load testing remain open. Initial interview languages are Tamil and English; stories are currently written in English. Additional requested languages are deferred until P0 checks pass.

More: [status](docs/STATUS.md) · [requirements](docs/PRD.md) · [architecture](docs/ARCHITECTURE.md)
