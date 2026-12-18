# Owner brief (redacted copy)

The owner's build brief, copied word for word from the handoff file except for redactions:
personal names and family details replaced with roles, shown in [brackets]. The original handoff
file (with the visual mockup) is held privately by the owner and is not in this repository.

## Overview

A showcase website for [the artist] Shuaib's classical paintings, in two halves: a public gallery that
feels like a quiet, elegant viewing room, and a dead-simple upload flow so Shuaib himself can add
paintings from his phone. He is not good with technology: basic phone photos, poor framing,
background clutter, one upload button is all he can manage. The system must rescue good paintings
from imperfect photos without ever betraying the artwork.

The core rule: Gemini orchestrates, code corrects. The Gemini model judges each photo, locates the
painting, decides what corrections are needed, and writes retake guidance. Deterministic code crops,
straightens, and applies small measured adjustments to the real pixels. No AI-regenerated or
AI-edited imagery, ever. Colour fidelity is a hard requirement: sRGB with embedded profile on every output.

## Architecture

- Frontend: Next.js on Vercel.
- Backend: [the owner's] Hetzner server. Holds the Gemini API key, receives uploads, runs image
  processing, stores originals and processed copies, and serves the approval queue. The browser
  must never see the API key.
- AI: a Google Gemini Flash-class multimodal model via API, called only from the backend.
- Storage: filesystem on the Hetzner server is fine for v1. Keep originals forever, untouched.
- Order of work: Phase 1 upload prototype first, reviewed before Phase 2 public gallery.
  Phase 3 (360 rooms, Three.js chateau) later.

## Assets

- 16 curated paintings (display copies, max 1600px, colour-managed sRGB) and two imperfect test
  photos (a painting photographed hanging on a wall, DSC04287; framed panels photographed on a
  table, DSC04235). Held privately; not in this repository.
- `assets/paintings.json`: manifest of 6 themed rooms, each painting's file, working title, story
  text, dimensions, aspect ratio. Titles are working titles; replace with the artist's real titles when known.

## Phase 1 (build first): image upload prototype

Goal: prove the intake pipeline end to end before building the public site.

1. Upload page: one big button, large text, nothing else to figure out. Works well on a phone.
   After upload, show one of two plain outcomes: "Thank you, your painting has been received" or one
   single retake instruction (see below). Never show scores, errors, or technical language.
2. Backend pipeline for each uploaded photo:
   a. Save the original untouched.
   b. Send the photo to Gemini with the assessment prompt below. Require structured JSON output.
   c. If Gemini cannot find the painting, or confidence is low: reject with guidance.
   d. Crop the painting out using Gemini's corner coordinates, with perspective correction so a photo
      taken at an angle becomes a straight-on rectangle. Cropping has no size limit, but the final crop
      must be at least 1200px on its long edge (1600px target) or it is rejected as too far away.
   e. Measure the corrections the crop needs, in code: white balance (gray-world channel gains),
      brightness (mean luminance vs target), contrast (histogram spread vs target), vibrancy (mean
      saturation vs target range). Express each as a percentage change.
   f. The 10% rule: if 3 or more of the 4 settings need more than 10% change, the photo is rejected
      and Shuaib is asked to retake it. If corrections are within the cap, apply them (never apply more
      than 10% on any single setting), colour-managed to sRGB.
   g. Hard rejects regardless of the 10% rule: severe blur, severe glare or flash hot spots, painting
      cut off by the frame edge, crop under 1200px, corners not found.
   h. Accepted photos go into an approval queue, NOT straight onto the site. [The owner] gets an admin
      view showing original, cropped result, the measurements, and approve/reject buttons. Only
      approved paintings publish. [The admins approve; Shuaib never sees this step.]
3. Retake guidance: exactly one instruction, in simple kind words, matched to the worst problem.
   Examples of the tone:
   - Too dark: "The photo is too dark. Please take it again near a window in daylight, with the flash off."
   - Blurry: "The photo is not sharp. Please hold the phone with both hands and tap the painting on the screen before taking the photo."
   - Too far: "The painting is too small in the photo. Please move closer so it fills the screen."
   - Glare: "There is a bright shine on the painting. Please turn off the flash, or move so the light is not reflecting."
   - Bad angle or clutter: "Please stand directly in front of the painting, with only the painting in the photo."
4. Gemini assessment prompt (use this, refine only with owner approval):

```
You are assessing a phone photo of a painting that will be displayed on a gallery website. The photographer is elderly and not technical. Look at the photo and return ONLY JSON with these fields:
{
  "painting_found": boolean,
  "corners": [{"x": 0-1000, "y": 0-1000} x4, clockwise from top-left, the outer corners of the canvas or frame],
  "corner_confidence": 0-1,
  "sharpness": 0-10,
  "exposure": "too_dark" | "ok" | "too_bright",
  "glare": "none" | "mild" | "severe",
  "painting_cut_off": boolean,
  "worst_issue": "none" | "too_dark" | "too_bright" | "blurry" | "glare" | "too_far" | "bad_angle" | "clutter" | "cut_off",
  "retake_guidance": "one short, kind, simple instruction for fixing the worst issue, or empty string if none"
}
Judge the photo, not the painting. A beautiful painting in a bad photo must score badly.
```

5. Prototype acceptance tests (show the owner the results):
   - The wall test photo: painting found, cropped out of the wall, straightened, accepted or rejected with a correct reason.
   - The table test photo: same, despite the table background.
   - A deliberately bad photo (dark, blurry, or glare): rejected with the correct single guidance sentence.
   - A good straight-on photo: accepted with corrections at or under the cap, colours matching the original.
   - Show before/after pairs and the measurement table for each test.

## Phase 2 (only after owner approves Phase 1): public gallery

Match the final mockup in the owner's handoff file:
- Arrival screen: The Forest Stream full-screen, title "The Shuaib Collection", one "Enter the
  Gallery" button. No chateau or stock imagery anywhere; his own work is the front door.
- Vestibule: the six rooms (Land & Water, Night & Winter, The Garden, Horses, The Stones, Quiet
  Rooms) with named thumbnails that jump to a painting.
- Painting pages: one painting per screen in a gilt frame on a warm light background, room name,
  title, story text from paintings.json, "Painting N of 16", previous/next.
- Focus view: tap a painting to see it large on a near-black backdrop; tap anywhere or the close
  button to return.
- Farewell screen at the end of the procession.
- Light theme, mobile-first, elegant serif typography, gilt accents. Approved uploads from Phase 1
  appear in the gallery; new paintings get a room assignment in the admin view.

## Phase 3 (later, do not build now)

360-degree panorama rooms, then a stylised Three.js chateau gallery. Mentioned only so Phase 1 and 2
choices do not block them.

## Hard rules

- No AI-generated or AI-edited imagery of the paintings, ever. Gemini judges; code corrects real pixels.
- Originals are never modified or deleted.
- Colour-managed output: sRGB with embedded profile on every file the site serves.
- API keys and secrets server-side only, in environment variables, never committed.
- The upload experience must stay one-button simple. If a feature adds a step for Shuaib, ask the owner first.
- Do not merge anything without the owner's explicit go-ahead per PR.

## How to work with the owner

- Start with Phase 1. Before coding, give the plan: stack choices for the backend, how each
  correction is measured, and how the 10% cap is enforced.
- Ask before adding any paid service or new dependency beyond Gemini.
- Show test results with before/after images, not just claims.
- Plain language, short updates, one question at a time.
